"""Email subjects and bodies, copied verbatim from the original WR-Agent so existing eval datasets still match.

Sending lives in ``wr_agent.google.gmail``.
"""

from __future__ import annotations

from wr_agent.config import REPORT_LABEL

BUTTON_STYLE = (
    "display: inline-block; background-color: #4CAF50; color: white; "
    "padding: 10px 20px; text-decoration: none; border-radius: 5px;"
)


def _view_button_label(master: bool) -> str:
    """'View Master Report' when the Master Report is linked, 'View Report' when it fell back to the weekly doc."""
    return f"View {'Master ' if master else ''}Report"


def fill_email(name: str, period_label: str, url: str) -> tuple[str, str]:
    """Subject and body of the create email asking the Employee to fill the report."""
    subject = f"[Fill {REPORT_LABEL}: {name}] {period_label}"
    body = (
        "Dear Colleague,<br><br>\n"
        f"<p>Your {REPORT_LABEL.lower()} has been created. "
        f"Please fill it out by clicking the button below.</p>\n"
        f"<p><a href={url!r} style={BUTTON_STYLE!r}>Open {REPORT_LABEL}</a></p>\n"
        "Best regards,<br>Weekly Report Agent"
    )
    return subject, body


def reminder_email(name: str, period_label: str, url: str) -> tuple[str, str]:
    """Subject and body of the reminder email for an unfilled report."""
    subject = f"[Reminder] [Fill {REPORT_LABEL}: {name}] {period_label}"
    body = (
        "Dear Colleague,<br><br>\n"
        f"This is a friendly reminder to complete your {REPORT_LABEL.lower()} "
        f"before the due date.<br><br>\n"
        f"<p><a href={url!r} style={BUTTON_STYLE!r}>Fill Out {REPORT_LABEL}</a></p>\n"
        "Kindly make sure the report is submitted on time to avoid delays "
        "in consolidating the team's progress.<br><br>\n"
        "Thank you for your cooperation and commitment!<br><br>\n"
        "Best regards,<br>Weekly Report Agent"
    )
    return subject, body


def share_email(name: str, period_label: str, url: str, master: bool, preview: str) -> tuple[str, str]:
    """Subject and body of the share email sent to the Report Recipients."""
    subject = f"[{REPORT_LABEL}: {name}] {period_label}"
    content = (
        f"<p>You can find the {REPORT_LABEL.lower()} for {name} here:</p>\n"
        f"<p><a href={url!r} style={BUTTON_STYLE!r}>{_view_button_label(master)}</a></p>\n"
        f"<div>{preview}</div>\n"
    )
    body = (
        '<div style="font-family: Arial, sans-serif;">'
        "<p>Dear all,</p>"
        f"{content}"
        "<p>Best regards,<br><br>Weekly Report Agent</p>"
        "</div>"
    )
    return subject, body


def unfilled_email(name: str, period_label: str, url: str, master: bool) -> tuple[str, str]:
    """Subject and body of the email sent when the shared report is unfilled."""
    subject = f"[Unfilled] [{REPORT_LABEL}: {name}] {period_label}"
    content = f"""
            <p>{name} would like to apologize for the unfilled weekly report this week, which may have caused
            inconvenience or disruption to our workflow.</p>

            <p>If {name} was unable to complete their weekly report, please kindly share the reason by replying
            to this email at your earliest convenience. This will help us understand and address any challenges that may
            have impacted the reporting process.</p>

            <p><a href={url!r} style={BUTTON_STYLE!r}>{_view_button_label(master)}</a></p>
        """
    body = f"""
        <div style="font-family: Arial, sans-serif;">
            <p>Dear all,</p>

            {content}

            <p>Best regards,<br><br>
            Weekly Report Agent</p>
        </div>
        """
    return subject, body


def error_log_email(title: str, period_label: str, total: int, successful: int, failed: int) -> tuple[str, str]:
    """Subject and body of the Error Log email."""
    subject = f"Error Log Report - {title}"
    body = f"""
        <html>
        <body style="font-family: Arial, sans-serif;">
            <h2>{title} - Error Log Report</h2>
            <p><strong>Date Range:</strong> {period_label}</p>
            <p><strong>Total Recipients:</strong> {total}</p>
            <p><strong>Successful:</strong> {successful}</p>
            <p><strong>Failed:</strong> {failed}</p>
            <p>Please see the attached markdown file for detailed error logs with full stacktraces.</p>
        </body>
        </html>
        """
    return subject, body


def error_log_attachment_name(title: str, period_label: str) -> str:
    """File name of the Error Log markdown attachment."""
    safe_title = title.lower().replace(" ", "_")
    safe_range = period_label.replace(" ", "_").replace("-", "_")
    return f"{safe_title}_{safe_range}_error_log.md"
