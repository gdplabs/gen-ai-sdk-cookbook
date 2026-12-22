"""Read (and, for case setups, prepare) WR-Agent's end state in Drive, Docs, Gmail and Sheets through GL Connectors.

The eval reads the same Admin account the target writes with, so it uses the target's own variables
(`AGENT.md`, "Configuration"): GLCONN_BASE_URL, GLCONN_PAT, WR_ADMIN_IDENTIFIER (Drive, Docs, Gmail),
WR_SHEETS_IDENTIFIER (Sheets), WR_MASTER_FOLDER_ID, WR_TEMPLATE_DOC_ID, WR_DATA_SPREADSHEET_ID.

Action names and request shapes are the target's own (`wr_agent/google/*.py`), checked with the skill's
`describe_connector.py`. Response shapes were confirmed on the live account (26 Nov 2026):
- `google_mail.get_email_details` returns the message flat (`id`, `payload`, `internal_date`), not under `message`
  as the spec says; both are accepted. `decode=True` gives the body as text.
- `google_drive.search_files` returns a list of files with `id`, `name`, `created_time`, `permissions[]`.

Every failed or empty-but-unexpected read raises StateReadError: the case is then an evaluation error, never FAIL.
"""

from __future__ import annotations

import os
import re
import time
from datetime import datetime, time as dtime, timedelta
from difflib import SequenceMatcher
from functools import cache
from typing import Any
from zoneinfo import ZoneInfo

from gl_connectors_sdk import GLConnectors

DOC_MIME = "application/vnd.google-apps.document"
FOLDER_MIME = "application/vnd.google-apps.folder"
ARCHIVE_FOLDER = "_eval_archive"  # where case setups move duplicate reports (a move, never a delete)
READ_ONLY = {"search_files", "get_file", "get_document", "values_get", "list_emails", "get_email_details"}
DOC_LINK = re.compile(r"docs\.google\.com/document/d/([A-Za-z0-9_-]+)")
# The WR email subjects (wr_agent/core/email_templates.py); the Error Log is not evaluated (quirk 5).
WR_SUBJECT = re.compile(r"^(\[Reminder\] \[Fill Weekly Report: |\[Fill Weekly Report: |\[Unfilled\] \[Weekly Report: |\[Weekly Report: )")


class StateReadError(RuntimeError):
    """The state could not be read: an evaluation error, not a FAIL."""


@cache
def _connectors() -> GLConnectors:
    return GLConnectors(api_base_url=os.environ["GLCONN_BASE_URL"])


def _env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise StateReadError(f"{name} is not set")
    return value


def _call(app: str, action: str, request: dict[str, Any]) -> Any:
    """Run one action as the Admin and return its data. Reads are retried; writes are not."""
    identifier = _env("WR_SHEETS_IDENTIFIER") if app == "google_sheets" else _env("WR_ADMIN_IDENTIFIER")
    try:
        response = _connectors().run(
            app_name=app,
            action=action,
            token=_env("GLCONN_PAT"),
            identifier=identifier,
            input_=request,
            max_attempts=3,
            replay_unsafe=action in READ_ONLY,
            timeout=60,
        )
        data = response.get_data()
    except Exception as error:  # noqa: BLE001 - every failed call is an evaluation error
        raise StateReadError(f"{app}.{action} failed: {error!r}") from error
    if isinstance(data, dict) and data.get("success") is False:
        raise StateReadError(f"{app}.{action} failed: {data.get('error')}")
    return data


# ---------------------------------------------------------------- Report Period (README "Report Period")


def current_period_label(now: datetime | None = None) -> str:
    """This week's Report Period, Sunday-Saturday in Asia/Jakarta: '22 November 2026 - 28 November 2026'.

    Written from the README's rule, not imported from the target, so a period bug in the target shows up.
    """
    tz = ZoneInfo("Asia/Jakarta")
    today = (now or datetime.now(tz)).astimezone(tz).date()
    start = today - timedelta(days=(today.weekday() + 1) % 7)  # back to Sunday
    end = start + timedelta(days=6)
    fmt = lambda d: datetime.combine(d, dtime.min).strftime("%d %B %Y")  # noqa: E731
    return f"{fmt(start)} - {fmt(end)}"


def report_title(name: str, period: str) -> str:
    return f"[Weekly Report: {name}] {period}"


# ---------------------------------------------------------------- Sheets


def read_tab(tab: str) -> list[dict[str, str]]:
    data = _call("google_sheets", "values_get", {"path": {"spreadsheetId": _env("WR_DATA_SPREADSHEET_ID"), "range": f"'{tab}'"}})
    values = (data or {}).get("values") if isinstance(data, dict) else None
    if not values:
        raise StateReadError(f"tab {tab!r} returned no rows: {str(data)[:200]}")
    header = [str(h) for h in values[0]]
    return [dict(zip(header, [str(c) for c in row] + [""] * (len(header) - len(row)), strict=False)) for row in values[1:]]


def employees() -> dict[str, str]:
    """Employee name -> email, from the `Employees` tab."""
    rows = {r.get("Name", "").strip(): r.get("Email", "").strip() for r in read_tab("Employees")}
    rows = {name: email for name, email in rows.items() if name and email}
    if not rows:
        raise StateReadError("the Employees tab has no employee")
    return rows


def recipients() -> dict[str, list[str]]:
    """Employee email -> Report Recipients, from the `Master Data` tab."""
    mapping = {}
    for row in read_tab("Master Data"):
        sender = row.get("Sender Email Address", "").strip()
        to = [e.strip() for e in row.get("To Email/Alias Address", "").split(",") if e.strip()]
        if sender and to:
            mapping[sender] = to
    return mapping


# ---------------------------------------------------------------- Drive and Docs


def _escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("'", "\\'")


def _search(query: str) -> list[dict[str, Any]]:
    data = _call("google_drive", "search_files", {"query": query, "page_size": 1000})
    if not isinstance(data, list):
        raise StateReadError(f"search_files returned {type(data).__name__}, expected a list: {str(data)[:200]}")
    return data


def find_children(parent_id: str, name: str, mime: str) -> list[dict[str, Any]]:
    q = f"'{parent_id}' in parents and name = '{_escape(name)}' and mimeType = '{mime}' and trashed = false"
    return _search(q)


def find_folder(parent_id: str, name: str, create: bool = False) -> str | None:
    found = find_children(parent_id, name, FOLDER_MIME)
    if found:
        return found[0]["id"]
    if not create:
        return None
    return _call("google_drive", "create_folder", {"name": name, "parent_folder_id": parent_id})["id"]


def week_folder_id(period: str, create: bool = False) -> str | None:
    """`<Weekly Reports>/<YYYY>/<Month>/<period>/` (README "Modes"), or None when it doesn't exist."""
    start = datetime.strptime(period.split(" - ")[0], "%d %B %Y")
    folder = _env("WR_MASTER_FOLDER_ID")
    for name in (str(start.year), start.strftime("%B"), period):
        folder = find_folder(folder, name, create=create)
        if folder is None:
            return None
    return folder


def report_docs(name: str, period: str) -> list[dict[str, Any]]:
    """Every non-trashed `[Weekly Report: {name}] {period}` doc in the week folder, oldest first."""
    folder = week_folder_id(period)
    if folder is None:
        return []
    docs = find_children(folder, report_title(name, period), DOC_MIME)
    return sorted(
        (
            {
                "id": d["id"],
                "title": d.get("name"),
                "created_time": d.get("created_time"),
                "folder_id": folder,
                "writers": sorted(
                    p.get("email_address", "") for p in d.get("permissions") or [] if p.get("role") in ("writer", "owner")
                ),
            }
            for d in docs
        ),
        key=lambda d: d["created_time"] or "",
    )


def master_doc_id(name: str) -> str | None:
    """`<Weekly Reports>/Employees/[Weekly Report: {name}] Master Data`, or None."""
    folder = find_folder(_env("WR_MASTER_FOLDER_ID"), "Employees")
    if folder is None:
        return None
    found = find_children(folder, f"[Weekly Report: {name}] Master Data", DOC_MIME)
    return found[0]["id"] if found else None


def doc_text(document_id: str) -> str:
    """The text of the doc's top-level paragraphs (tables ignored, like the target's fill check)."""
    doc = _call("google_docs", "get_document", {"document_id": document_id})
    content = (doc or {}).get("body", {}).get("content") if isinstance(doc, dict) else None
    if content is None:
        raise StateReadError(f"get_document {document_id}: no body.content in {str(doc)[:200]}")
    parts = []
    for element in content:
        for run in (element.get("paragraph") or {}).get("elements", []):
            parts.append((run.get("text_run") or {}).get("content", ""))
    text = "".join(parts)
    if content and len(content) > 1 and not text.strip() and not any(e.get("table") for e in content):
        raise StateReadError(f"get_document {document_id}: {len(content)} elements but no text extracted")
    return text


def doc_end_index(document_id: str) -> int:
    doc = _call("google_docs", "get_document", {"document_id": document_id})
    return max(int(e.get("end_index", 1)) for e in doc["body"]["content"])


def _normalize(text: str) -> str:
    text = re.sub(r"^\[Weekly Report:.*?\][^\n]*(\n|$)", "", text, flags=re.MULTILINE)
    return "\n".join(line.strip() for line in text.split("\n") if line.strip())


def similarity_to_template(document_id: str) -> float:
    """How close the report is to the Template, title lines and blank lines ignored (README "remind")."""
    return SequenceMatcher(None, _normalize(doc_text(_env("WR_TEMPLATE_DOC_ID"))), _normalize(doc_text(document_id))).ratio()


# ---------------------------------------------------------------- Gmail


def _header(message: dict[str, Any], name: str) -> str:
    return next((h["value"] for h in message["payload"].get("headers") or [] if h["name"].lower() == name.lower()), "")


def _body_text(payload: dict[str, Any]) -> str:
    parts = [str((payload.get("body") or {}).get("data") or "")]
    for part in payload.get("parts") or []:
        parts.append(_body_text(part))
    return "\n".join(parts)


def sent_wr_emails(after_epoch: float) -> list[dict[str, Any]]:
    """The WR emails (fill, reminder, share, unfilled; not the Error Log) the Admin sent since `after_epoch`."""
    query = f"in:sent after:{int(after_epoch) - 1}"
    data = _call("google_mail", "list_emails", {"query": query, "max_results": 100})
    if isinstance(data, dict) and data.get("next_page_token"):
        raise StateReadError(f"more than 100 emails match {query!r}")
    listed = [] if isinstance(data, dict) and data.get("result_size_estimate") == 0 else (data or {}).get("messages")
    if listed is None:
        raise StateReadError(f"list_emails: no messages list in {str(data)[:200]}")
    emails = []
    for item in listed:
        details = _call("google_mail", "get_email_details", {"email_id": item["id"], "decode": True})
        message = details.get("message", details) if isinstance(details, dict) else None
        if not message or "payload" not in message:
            raise StateReadError(f"get_email_details {item['id']}: no payload in {str(details)[:200]}")
        if int(message.get("internal_date") or 0) < int(after_epoch * 1000) - 1000:
            continue
        subject = _header(message, "Subject")
        if not WR_SUBJECT.match(subject):
            continue
        body = _body_text(message["payload"])
        emails.append(
            {
                "subject": subject,
                "to": sorted(e.strip().lower() for e in _header(message, "To").split(",") if e.strip()),
                "doc_ids": sorted(set(DOC_LINK.findall(body))),
                "internal_date": int(message.get("internal_date") or 0),
            }
        )
    return sorted(emails, key=lambda e: (e["internal_date"], e["subject"]))


def error_log_count(after_epoch: float) -> int:
    """How many Error Log emails were sent since `after_epoch` (each run sends one last: a completion marker)."""
    query = f'in:sent after:{int(after_epoch) - 1} subject:"Error Log Report"'
    data = _call("google_mail", "list_emails", {"query": query, "max_results": 50})
    return len((data or {}).get("messages") or [])


# ---------------------------------------------------------------- writes, for case setups only


def move_to_archive(file_id: str, from_folder: str) -> None:
    """Move a duplicate report out of the week folder (reversible; never a delete)."""
    archive = find_folder(_env("WR_MASTER_FOLDER_ID"), ARCHIVE_FOLDER, create=True)
    _call("google_drive", "update_file", {"id": file_id, "add_parents": archive, "remove_parents": from_folder})


def copy_template(title: str, folder_id: str) -> str:
    copied = _call("google_drive", "copy_file", {"id": _env("WR_TEMPLATE_DOC_ID"), "name": title, "parent_folder_id": folder_id})
    return copied["id"]


def insert_heading(document_id: str, title: str) -> None:
    """Put the report title on top, as the target's create does (`wr_agent/google/docs.py`)."""
    text = f"{title}\n"
    _call("google_docs", "update_document", {"document_id": document_id, "requests": [
        {"insertText": {"text": text, "location": {"index": 1}}},
        {"updateParagraphStyle": {"range": {"startIndex": 1, "endIndex": len(title) + 1},
                                  "paragraphStyle": {"namedStyleType": "HEADING_1"}, "fields": "namedStyleType"}},
    ]})


def append_text(document_id: str, text: str) -> None:
    end = doc_end_index(document_id)
    _call("google_docs", "update_document", {"document_id": document_id, "requests": [{"insertText": {"text": text, "location": {"index": end - 1}}}]})


def wait(seconds: float) -> None:
    time.sleep(seconds)
