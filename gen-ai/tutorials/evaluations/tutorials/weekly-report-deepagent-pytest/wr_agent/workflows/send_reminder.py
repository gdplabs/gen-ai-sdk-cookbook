"""Remind: email one Employee whose current Weekly Report is still unfilled."""

from __future__ import annotations

from wr_agent.config import REPORT_LABEL
from wr_agent.core import email_templates
from wr_agent.core.directory import Employee
from wr_agent.google import docs, drive
from wr_agent.workflows.context import RunContext, find_current_report, report_not_found, send_and_report


def send_reminder(ctx: RunContext, employee: Employee) -> str:
    """Email the Employee a reminder if their current report is still unfilled."""
    report = find_current_report(ctx, employee)
    if not report:
        return report_not_found(ctx, employee)  # counts as a success, as in the original
    url = drive.doc_url(report)
    unfilled, similarity = docs.is_unfilled(ctx.gl, report["id"], ctx.settings.template_doc_id)
    if not unfilled:
        return (
            f"Report already filled for {employee.name}\n\n"
            f"Report Period: {ctx.period.label}\n"
            f"Similarity to template: {similarity:.2%}\n"
            f"Document URL: {url}\n\n"
            f"Reminder email was NOT sent - report appears to be completed."
        )
    subject, body = email_templates.reminder_email(employee.name, ctx.period.label, url)
    status = send_and_report(ctx, [employee.email], subject, body)
    return (
        f"Successfully sent reminder for {REPORT_LABEL.lower()}: {employee.name}\n\n"
        f"Report Period: {ctx.period.label}\n"
        f"Document URL: {url}\n"
        f"Reminder sent to: {employee.email}\n"
        f"Email status: {status}"
    )
