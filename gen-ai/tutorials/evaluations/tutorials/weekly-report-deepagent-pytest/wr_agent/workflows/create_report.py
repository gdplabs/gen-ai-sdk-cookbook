"""Create: make one Employee's Weekly Report from the Template and email them the link."""

from __future__ import annotations

import logging

from wr_agent.config import REPORT_LABEL
from wr_agent.core import email_templates
from wr_agent.core.directory import Employee
from wr_agent.core.period import report_title
from wr_agent.google import docs, drive
from wr_agent.workflows.context import RunContext, send_and_report, week_folder

logger = logging.getLogger(__name__)


def create_report(ctx: RunContext, employee: Employee) -> str:
    """Create the Employee's report from the Template and email them the link."""
    folder = week_folder(ctx)
    title = report_title(employee.name, ctx.period)
    copied = drive.copy_template(ctx.gl, ctx.settings.template_doc_id, title, folder)
    url = drive.doc_url(copied)
    try:
        docs.insert_heading(ctx.gl, copied["id"], title)
    except Exception as e:  # noqa: BLE001 - not critical, as in the original
        logger.warning("Failed to add heading to %s: %s", title, e)
    drive.grant_quietly(ctx.gl, copied["id"], employee.email, "writer")
    status = send_and_report(ctx, [employee.email], *email_templates.fill_email(employee.name, ctx.period.label, url))
    return (
        f"Successfully created {REPORT_LABEL.lower()}: {title}\n\n"
        f"Document URL: {url}\n"
        f"Notification sent to: {employee.email}\n"
        f"Email status: {status}"
    )
