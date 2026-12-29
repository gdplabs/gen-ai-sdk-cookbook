"""Docs operations: the report heading, the "filled" check, the Master Report, and the email preview."""

from __future__ import annotations

import html
import logging
import re
from difflib import SequenceMatcher
from typing import Any

from wr_agent.config import REPORT_LABEL, SIMILARITY_THRESHOLD
from wr_agent.google import drive
from wr_agent.google.client import GLClient

logger = logging.getLogger(__name__)

_TITLE_TAG = rf"^\[{re.escape(REPORT_LABEL)}:.*?\]"  # "[Weekly Report: ...]" at the start of a line
HEADER_PREFIX = re.compile(_TITLE_TAG + r"\s*")
TITLE_LINE = re.compile(_TITLE_TAG + r"[^\n]*(\n|$)", flags=re.MULTILINE)


def insert_heading(gl: GLClient, document_id: str, title: str) -> None:
    """Put the report title at the top as HEADING_1 (the original does this when the Master Report is on)."""
    text = f"{title}\n"
    requests = [
        {"insertText": {"text": text, "location": {"index": 1}}},
        {
            "updateParagraphStyle": {
                "range": {"startIndex": 1, "endIndex": 1 + len(text.strip())},
                "paragraphStyle": {"namedStyleType": "HEADING_1"},
                "fields": "namedStyleType",
            }
        },
    ]
    gl.call("google_docs", "update_document", {"document_id": document_id, "requests": requests})


def paragraph_text(paragraph: dict[str, Any]) -> str:
    """The plain text of a Google Docs paragraph."""
    return "".join((e.get("text_run") or {}).get("content", "") for e in paragraph.get("elements", []))


def read_text(gl: GLClient, document_id: str) -> str:
    """Text of the top-level paragraphs only; tables are ignored, as in the original."""
    doc = gl.call("google_docs", "get_document", {"document_id": document_id})
    parts = [paragraph_text(el["paragraph"]) for el in doc.get("body", {}).get("content", []) if el.get("paragraph")]
    return "".join(parts)


def normalize_for_similarity(text: str) -> str:
    """Drop '[Weekly Report: ...]' title lines and blank lines before comparing a report with the Template."""
    text = TITLE_LINE.sub("", text)
    return "\n".join(line.strip() for line in text.split("\n") if line.strip())


def is_unfilled(gl: GLClient, report_id: str, template_id: str) -> tuple[bool, float]:
    """True when the report is still >= 95% similar to the Template. A failed check counts as filled."""
    try:
        similarity = SequenceMatcher(
            None,
            normalize_for_similarity(read_text(gl, template_id)),
            normalize_for_similarity(read_text(gl, report_id)),
        ).ratio()
    except Exception:  # noqa: BLE001 - same fallback as the original
        logger.exception("Similarity check failed; treating the report as filled")
        return False, 0.0
    return similarity >= SIMILARITY_THRESHOLD, similarity


def find_or_create_master_report(gl: GLClient, master_folder_id: str, name: str) -> tuple[str, str]:
    """The Employee's Master Report in ``<master>/Employees/``: '[Weekly Report: {name}] Master Data'."""
    employees_folder = drive.find_or_create_folder(gl, master_folder_id, "Employees")
    title = f"[{REPORT_LABEL}: {name}] Master Data"
    existing = drive.find_child(gl, employees_folder, title, drive.DOC_MIME)
    if existing:
        return existing["id"], drive.doc_url(existing)
    created = gl.call("google_docs", "create_document", {"title": title, "folder_parent_id": employees_folder})
    doc_id = created["document_id"]
    return doc_id, drive.doc_url_for(doc_id)


def prepend_to_master(gl: GLClient, report_id: str, master_id: str) -> None:
    """Copy the whole report to the top of the Master Report.

    Then strip the '[Weekly Report: X] ' prefix from its first paragraph so the block heading is just the period.
    """
    gl.call(
        "google_docs",
        "copy_content",
        {
            "source_document_id": report_id,
            "destination_document_id": master_id,
            "destination_index": 1,
            "add_ending_page_break": True,
        },
    )
    doc = gl.call("google_docs", "get_document", {"document_id": master_id})
    first = next((el for el in doc.get("body", {}).get("content", []) if el.get("paragraph")), None)
    if not first:
        return
    match = HEADER_PREFIX.match(paragraph_text(first["paragraph"]))
    if match:
        start = first.get("start_index", 1)
        end = start + len(match.group(0).encode("utf-16-le")) // 2
        gl.call(
            "google_docs",
            "update_document",
            {
                "document_id": master_id,
                "requests": [{"deleteContentRange": {"range": {"startIndex": start, "endIndex": end}}}],
            },
        )


def preview_html(gl: GLClient, report_id: str) -> str:
    """The report's <body> as HTML for the share email, falling back to escaped plain text."""
    try:
        exported = drive.export_html(gl, report_id)
    except Exception:  # noqa: BLE001
        logger.exception("HTML export failed; using plain text preview")
        exported = ""
    body_start, body_end = exported.find("<body"), exported.find("</body>")
    if body_start != -1 and body_end != -1:
        content = exported[exported.find(">", body_start) + 1 : body_end].strip()
        if content:
            return content
    return html.escape(read_text(gl, report_id)).replace("\n", "<br>")
