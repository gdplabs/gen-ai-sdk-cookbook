"""What every per-Employee workflow shares: the run's context and the "send, but don't fail" email step."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from wr_agent.config import REPORT_LABEL, Settings
from wr_agent.core.directory import Employee
from wr_agent.core.period import ReportPeriod
from wr_agent.google import drive, gmail
from wr_agent.google.client import GLClient

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RunContext:
    """What every per-Employee step needs: the client, the settings and the Report Period."""

    gl: GLClient
    settings: Settings
    period: ReportPeriod
    # Resolved once per run so Employees don't each repeat the year/month/period lookups. None when that
    # lookup failed: each Employee then tries on its own, so failures are reported per Employee as before.
    week_folder_id: str | None = None


def week_folder(ctx: RunContext) -> str:
    """This run's ``<YYYY>/<Month>/<Report Period>/`` folder, created on demand (as remind/share also do)."""
    return ctx.week_folder_id or drive.week_folder(ctx.gl, ctx.settings.master_folder_id, ctx.period)


def find_current_report(ctx: RunContext, employee: Employee) -> dict[str, Any] | None:
    """The Employee's Weekly Report for this run's period."""
    return drive.find_weekly_report(ctx.gl, week_folder(ctx), employee.name, ctx.period)


def report_not_found(ctx: RunContext, employee: Employee) -> str:
    """The message for an Employee with no report in the current Report Period."""
    return (
        f"{REPORT_LABEL} document not found for {employee.name} ({ctx.period.label}). Please create the report first."
    )


def send_and_report(ctx: RunContext, to: list[str], subject: str, body: str) -> str:
    """Send an email and describe the outcome; a failed send is reported, not raised (as in the original)."""
    try:
        return f"Email sent successfully. Message ID: {gmail.send(ctx.gl, to, subject, body)}"
    except Exception as e:  # noqa: BLE001
        logger.warning("Failed to send email '%s': %s", subject, e)
        return f"Failed to send email: {e}"
