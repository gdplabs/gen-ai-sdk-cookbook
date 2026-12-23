"""The batch run behind the ``employee_weekly_report_orchestrator`` tool.

It filters Employees, runs one Mode for each in parallel, sends the Error Log, and returns the original's summary
text.
"""

from __future__ import annotations

import logging
import time
import traceback
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal

from gl_connectors_sdk.models.file import ConnectorFile

from wr_agent.config import RUNS_DIR, Settings
from wr_agent.core import email_templates
from wr_agent.core.directory import Employee, filter_by_groups
from wr_agent.core.period import ReportPeriod, report_period
from wr_agent.core.run_request import Mode, RunRequest
from wr_agent.google import drive, gmail
from wr_agent.google.client import GLClient
from wr_agent.google.sheets import load_employees, load_recipient_mapping
from wr_agent.workflows.context import RunContext
from wr_agent.workflows.create_report import create_report
from wr_agent.workflows.send_reminder import send_reminder
from wr_agent.workflows.share_report import share_report

logger = logging.getLogger(__name__)
SUMMARY_LIST_LIMIT = 10  # Employees listed per summary block, as in the original

# Stands in for "every Employee" when a whole share run fails before any Employee starts (as in the original).
ALL_EMPLOYEES = Employee("ALL", "N/A")

Handler = Callable[[RunContext, Employee, list[str]], str]
HANDLERS: dict[Mode, Handler] = {
    Mode.CREATE: lambda ctx, employee, _recipients: create_report(ctx, employee),
    Mode.REMIND: lambda ctx, employee, _recipients: send_reminder(ctx, employee),
    Mode.SHARE: share_report,
}


@dataclass(frozen=True)
class Outcome:
    """What happened to one Employee. ``detail`` is the result text, or the error / skip reason."""

    employee: Employee
    status: Literal["success", "failed", "skipped"]
    detail: Any


@dataclass
class BatchResult:
    """The outcome of one batch run."""

    mode: Mode
    total: int
    outcomes: list[Outcome] = field(default_factory=list)

    def _with(self, status: str) -> list[Outcome]:
        return [o for o in self.outcomes if o.status == status]

    @property
    def successful(self) -> list[Outcome]:
        """The Employees processed successfully."""
        return self._with("success")

    @property
    def failed(self) -> list[Outcome]:
        """The Employees that failed."""
        return self._with("failed")

    @property
    def skipped(self) -> list[Outcome]:
        """The Employees skipped."""
        return self._with("skipped")


def _process(ctx: RunContext, mode: Mode, employee: Employee, mapping: dict[str, list[str]] | None) -> Outcome:
    recipients: list[str] = []
    if mode is Mode.SHARE:
        if not mapping:
            return Outcome(employee, "skipped", "Recipient mapping not available")
        recipients = mapping.get(employee.email, [])
        if not recipients:
            return Outcome(employee, "skipped", "No recipient mapping found")
    try:
        # No retry here: a step that already wrote (copied a doc, sent an email) must not run again.
        # Read-only connector calls are retried inside GLClient instead.
        return Outcome(employee, "success", HANDLERS[mode](ctx, employee, recipients))
    except Exception as e:  # noqa: BLE001 - every failure goes to the error log
        logger.exception("Failed processing %s", employee.name)
        return Outcome(employee, "failed", e)


def _run_parallel(
    ctx: RunContext,
    mode: Mode,
    employees: list[Employee],
    mapping: dict[str, list[str]] | None,
    max_workers: int,
) -> list[Outcome]:
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = []
        for employee in employees:
            futures.append(pool.submit(_process, ctx, mode, employee, mapping))
            time.sleep(0.1)  # stagger starts, as the original does
        return [f.result() for f in futures]


def _error_detail(error: Any) -> str:
    if isinstance(error, BaseException):
        trace = "".join(traceback.format_exception(type(error), error, error.__traceback__))
        return f"\n<details><summary>Click here for stacktrace</summary>\n\n```\n{trace}\n```\n</details>\n\n"
    return f"```\n{error}\n```\n\n"


def error_log_markdown(result: BatchResult) -> str:
    """The Error Log as markdown, attached to the Error Log email."""
    successful, failed = result.successful, result.failed
    content = f"# {result.mode.labels.error_log} - Error Log Report\n\n"
    content += f"**Total Recipients:** {result.total}\n**Successful:** {len(successful)}\n**Failed:** {len(failed)}\n\n"
    if failed:
        content += "## Failed Recipients\n\n"
        for o in failed:
            content += f"### Error for {o.employee.name}\n" + _error_detail(o.detail)
    if successful:
        content += "## Successful Recipients\n\n"
        for o in successful:
            content += f"- {o.employee.name} ({o.employee.email})\n"
    return content


def _list_section(heading: str, outcomes: list[Outcome], more: str) -> list[str]:
    """One block of the summary: up to SUMMARY_LIST_LIMIT Employees, then a count of the rest."""
    shown = outcomes[:SUMMARY_LIST_LIMIT]
    lines = [heading] + [f"  - {o.employee.name} ({o.employee.email}): {o.detail}" for o in shown]
    if len(outcomes) > SUMMARY_LIST_LIMIT:
        lines.append(f"  ... and {len(outcomes) - SUMMARY_LIST_LIMIT} more {more}")
    return lines


def format_summary(result: BatchResult) -> str:
    """The tool's summary text, as in the original."""
    lines = [
        f"=== {result.mode.labels.summary} Summary ===",
        f"Total employees: {result.total}",
        f"Successful: {len(result.successful)}",
        f"Failed: {len(result.failed)}",
        f"Skipped: {len(result.skipped)}",
    ]
    if result.skipped:
        lines += _list_section("\nSkipped employees (no recipient mapping):", result.skipped, "skipped")
    if result.failed:
        lines += _list_section("\nFailed employees:", result.failed, "failures")
    return "\n".join(lines)


def _send_error_log(ctx: RunContext, result: BatchResult) -> tuple[bool, str]:
    """Send the Error Log email (also when nothing failed). Returns (sent, markdown)."""
    markdown = error_log_markdown(result)
    if not result.successful and not result.failed:  # every Employee was skipped
        return False, markdown
    title = result.mode.labels.error_log
    subject, body = email_templates.error_log_email(
        title, ctx.period.label, result.total, len(result.successful), len(result.failed)
    )
    attachment = ConnectorFile(
        file=markdown.encode("utf-8"),
        filename=email_templates.error_log_attachment_name(title, ctx.period.label),
        content_type="text/markdown",
    )
    try:
        gmail.send(ctx.gl, list(ctx.settings.error_log_recipients), subject, body, attachments=[attachment])
        return True, markdown
    except Exception:  # noqa: BLE001
        logger.exception("Failed to send the Error Log email")
        return False, markdown


def _write_run_log(mode: str, period_label: str, result: str, details: str) -> None:
    """Save every run (including early exits and errors) under workspace/runs/ for the agent to read back."""
    try:
        RUNS_DIR.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S_%f")
        text = f"# Run: {mode} ({period_label})\n\nStarted: {stamp}\n\n## Result\n\n```\n{result}\n```\n"
        (RUNS_DIR / f"{stamp}_{mode}.md").write_text(text + (f"\n{details}" if details else ""), "utf-8")
    except OSError:
        logger.exception("Could not write the run log")


def _resolve_week_folder(gl: GLClient, settings: Settings, period: ReportPeriod) -> str | None:
    """Find or create this run's week folder once, before the parallel workers start (so they never race)."""
    try:
        return drive.week_folder(gl, settings.master_folder_id, period)
    except Exception:  # noqa: BLE001 - each Employee retries the lookup itself and fails on its own
        logger.exception("Failed to resolve the week folder up front")
        return None


def _execute(request: RunRequest, settings: Settings | None, log: dict[str, str]) -> str:
    """The run itself. Fills ``log`` with what the run log should record."""
    period = report_period(next_period=request.uses_next_period, prev_weeks=request.prev_weeks)
    log["period"] = period.label
    if request.mode is Mode.ASK_DATE:  # needs no settings or network
        return f"Report Period: {period.label}"

    settings = settings or Settings.from_env()

    gl = GLClient(settings)

    employees = filter_by_groups(load_employees(gl, settings.data_spreadsheet_id), request.group_names)
    if not employees:
        return f"No employees found for groups: {', '.join(request.group_names)}"
    if request.employee_names:
        employees = [e for e in employees if e.name in request.employee_names]
    if request.skip_employees:
        employees = [e for e in employees if e.name not in request.skip_employees]
    if not employees:
        return "No employees to process after filtering"

    ctx = RunContext(gl=gl, settings=settings, period=period, week_folder_id=_resolve_week_folder(gl, settings, period))
    result = BatchResult(mode=request.mode, total=len(employees))
    mapping = None
    if request.mode is Mode.SHARE:
        try:
            mapping = load_recipient_mapping(gl, settings.data_spreadsheet_id)
        except Exception as e:  # noqa: BLE001 - recorded like the original, prefix doubled as there
            reason = f"Failed to fetch recipient mapping: Failed to fetch recipient mapping: {e}"
            result.outcomes.append(Outcome(ALL_EMPLOYEES, "failed", reason))
    if not result.outcomes:
        result.outcomes = _run_parallel(ctx, request.mode, employees, mapping, request.max_workers)

    sent, markdown = _send_error_log(ctx, result)
    summary = format_summary(result)
    if sent:
        summary += "\n\n✉️ Error log email sent to configured recipients."
    elif result.failed:
        recipients = list(settings.error_log_recipients)
        summary += f"\n\n⚠️ Error log email was NOT sent (check logs for details). Recipients configured: {recipients}"

    per_employee = "\n\n".join(f"### {o.employee.name}\n{o.detail}" for o in result.successful)
    log["details"] = markdown + (f"\n## Details\n\n{per_employee}\n" if per_employee else "")
    return summary


def run_orchestrator(request: RunRequest, settings: Settings | None = None) -> str:
    """Run one Mode and return the same summary text as the original tool. Every run is logged to disk."""
    log = {"period": "n/a", "details": ""}
    try:
        result = _execute(request, settings, log)
    except Exception as e:  # noqa: BLE001
        logger.exception("Weekly report handler failed")
        result = f"ERROR: Weekly report handler failed: {e}"
        log["details"] = f"## Traceback\n\n```\n{traceback.format_exc()}\n```\n"
    _write_run_log(request.mode.value, log["period"], result, log["details"])
    return result
