"""Share: add one Employee's Weekly Report to their Master Report and email it to their Report Recipients."""

from __future__ import annotations

import logging

from wr_agent.config import REPORT_LABEL
from wr_agent.core import email_templates
from wr_agent.core.directory import Employee
from wr_agent.google import docs, drive, gmail
from wr_agent.workflows.context import RunContext, find_current_report, report_not_found, send_and_report

logger = logging.getLogger(__name__)


def _update_master_report(ctx: RunContext, employee: Employee, report_id: str, recipients: list[str]) -> str:
    """Prepend the report to the Master Report, share it, and return its URL."""
    master_id, master_url = docs.find_or_create_master_report(ctx.gl, ctx.settings.master_folder_id, employee.name)
    docs.prepend_to_master(ctx.gl, report_id, master_id)
    for email in recipients:
        drive.grant_quietly(ctx.gl, master_id, email, "reader")
    if employee.email not in recipients:
        drive.grant_quietly(ctx.gl, master_id, employee.email, "writer")
    return master_url


def share_report(ctx: RunContext, employee: Employee, recipients: list[str]) -> str:
    """Add the report to the Master Report and email it to the Report Recipients."""
    report = find_current_report(ctx, employee)
    if not report:
        raise RuntimeError(report_not_found(ctx, employee))  # counts as a failure, as in the original
    report_url = drive.doc_url(report)

    share_url, master_ok = report_url, False
    try:
        share_url, master_ok = _update_master_report(ctx, employee, report["id"], recipients), True
    except Exception:  # noqa: BLE001 - fall back to the weekly report link
        logger.exception("Master Report failed for %s; sharing the weekly report instead", employee.name)

    to = list(dict.fromkeys([*recipients, employee.email]))
    unfilled, similarity = docs.is_unfilled(ctx.gl, report["id"], ctx.settings.template_doc_id)
    if unfilled:
        subject, body = email_templates.unfilled_email(employee.name, ctx.period.label, share_url, master_ok)
        try:
            message_id = gmail.send(ctx.gl, to, subject, body)
        except Exception as e:  # noqa: BLE001
            return f"Failed to send unfilled notification email: {e}"
        return (
            f"⚠️ Unfilled report detected for {employee.name}\n\n"
            f"Report Period: {ctx.period.label}\n"
            f"Similarity to template: {similarity:.2%}\n"
            f"Report Document URL: {report_url}\n"
            f"Unfilled notification sent to: {', '.join(to)}\n"
            f"Email Message ID: {message_id}\n\n"
            f"Note: Distribution email was NOT sent to stakeholders. "
            f"Recipients have been notified to complete the report."
        )

    preview = docs.preview_html(ctx.gl, report["id"])
    subject, body = email_templates.share_email(employee.name, ctx.period.label, share_url, master_ok, preview)
    status = send_and_report(ctx, to, subject, body)
    message = (
        f"Successfully shared {REPORT_LABEL.lower()}: {employee.name}\n\n"
        f"Report Period: {ctx.period.label}\n"
        f"Report Document URL: {share_url}\n"
        f"Distribution sent to: {', '.join(to)}\n"
        f"Email status: {status}"
    )
    if share_url != report_url:
        message += f"\n\nNote: Master document URL was shared. Weekly report URL: {report_url}"
    return message
