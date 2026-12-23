"""Drive operations: the folder tree, finding and copying Weekly Reports, and sharing."""

from __future__ import annotations

import logging
import threading
from typing import Any

from wr_agent.core.period import ReportPeriod, report_title
from wr_agent.google.client import GLClient

logger = logging.getLogger(__name__)

FOLDER_MIME = "application/vnd.google-apps.folder"
DOC_MIME = "application/vnd.google-apps.document"

# Workers share one folder tree; serialise find-or-create so two threads don't make twin folders.
_folder_lock = threading.Lock()


def doc_url_for(doc_id: str) -> str:
    """The edit URL of a Google Doc."""
    return f"https://docs.google.com/document/d/{doc_id}/edit"


def doc_url(file: dict[str, Any]) -> str:
    """Link for a Drive file record, preferring the one Drive returned."""
    return file.get("web_view_link") or doc_url_for(file["id"])


def _escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("'", "\\'")


def find_child(gl: GLClient, parent_id: str, name: str, mime_type: str) -> dict[str, Any] | None:
    """First non-trashed child of ``parent_id`` with this exact name and type."""
    query = f"'{parent_id}' in parents and name = '{_escape(name)}' and mimeType = '{mime_type}' and trashed = false"
    files = gl.call("google_drive", "search_files", {"query": query, "page_size": 1})
    return files[0] if files else None


def list_children(gl: GLClient, parent_id: str) -> list[dict[str, Any]]:
    """Every non-trashed item directly inside ``parent_id``."""
    query = f"'{parent_id}' in parents and trashed = false"
    return gl.call("google_drive", "search_files", {"query": query, "page_size": 1000})


def move(gl: GLClient, file_id: str, new_parent_id: str, old_parent_id: str) -> None:
    """Move a file from one parent folder to another."""
    gl.call(
        "google_drive", "update_file", {"id": file_id, "add_parents": new_parent_id, "remove_parents": old_parent_id}
    )


def find_or_create_folder(gl: GLClient, parent_id: str, name: str) -> str:
    """The id of the named child folder, created if it doesn't exist."""
    with _folder_lock:
        existing = find_child(gl, parent_id, name, FOLDER_MIME)
        if existing:
            return existing["id"]
        logger.info("Creating folder %s", name)
        return gl.call("google_drive", "create_folder", {"name": name, "parent_folder_id": parent_id})["id"]


def week_folder(gl: GLClient, master_folder_id: str, period: ReportPeriod) -> str:
    """``<master>/<YYYY>/<Month>/<Report Period>/``, created on demand (as remind/share also do)."""
    year_id = find_or_create_folder(gl, master_folder_id, period.year_folder)
    month_id = find_or_create_folder(gl, year_id, period.month_folder)
    return find_or_create_folder(gl, month_id, period.label)


def find_weekly_report(gl: GLClient, folder_id: str, name: str, period: ReportPeriod) -> dict[str, Any] | None:
    """The Employee's Weekly Report for the period, or None.

    A failed search also returns None, as in the original, so Remind reports it as 'not found' (success) and Share
    as a failure.
    """
    try:
        return find_child(gl, folder_id, report_title(name, period), DOC_MIME)
    except Exception:  # noqa: BLE001
        logger.exception("Error searching for the Weekly Report of %s", name)
        return None


def copy_template(gl: GLClient, template_id: str, title: str, folder_id: str) -> dict[str, Any]:
    """Copy the Template into the folder under the given title."""
    return gl.call("google_drive", "copy_file", {"id": template_id, "name": title, "parent_folder_id": folder_id})


def grant(gl: GLClient, file_id: str, email: str, role: str) -> None:
    """Give an email address a role on a file."""
    gl.call(
        "google_drive",
        "create_permission",
        {"file_id": file_id, "role": role, "type": "user", "email_address": email, "send_notification_email": False},
    )


def grant_quietly(gl: GLClient, file_id: str, email: str, role: str) -> None:
    """Grant access, logging (not raising) a failure: the original never fails a run over a permission."""
    try:
        grant(gl, file_id, email, role)
    except Exception as e:  # noqa: BLE001
        logger.warning("Failed to give %s %s access to %s: %s", email, role, file_id, e)


def export_html(gl: GLClient, file_id: str) -> str:
    """The file exported as HTML."""
    return gl.file_text(gl.call("google_drive", "download_file", {"id": file_id, "export_format": "html"}))
