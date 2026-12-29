"""Send email as the Admin."""

from __future__ import annotations

from wr_agent.google.client import GLClient


def send(gl: GLClient, to: list[str], subject: str, html_body: str, attachments: list | None = None) -> str:
    """Send one email and return its message id.

    GL Connectors has no Reply-To, and the original's tracking CC is dropped.
    """
    params = {"mail_to": to, "mail_subject": subject, "mail_body": html_body}
    if attachments:
        params["mail_attachments"] = attachments
    result = gl.call("google_mail", "send_email", params)
    return str(result.get("id", "unknown")) if isinstance(result, dict) else "unknown"
