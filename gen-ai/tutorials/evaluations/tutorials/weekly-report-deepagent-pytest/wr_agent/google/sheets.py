"""Read the Employee Directory and Report Recipient mapping from the data spreadsheet."""

from __future__ import annotations

from wr_agent.config import (
    EMAIL_COLUMN,
    EMPLOYEE_EMAIL_COLUMN,
    EMPLOYEES_TAB,
    GROUPS_COLUMN,
    NAME_COLUMN,
    RECIPIENT_COLUMN,
    RECIPIENTS_TAB,
)
from wr_agent.core.directory import Employee, employees_from_rows, recipients_from_rows
from wr_agent.google.client import GLClient


def read_tab(gl: GLClient, spreadsheet_id: str, tab: str, required: tuple[str, ...]) -> list[dict[str, str]]:
    """Read a tab as a list of rows keyed by the header row.

    Raises if any ``required`` header is missing, even when the tab has no data rows: a renamed column would
    otherwise make every row look empty and the run would quietly skip everyone.
    """
    data = gl.call("google_sheets", "values_get", {"path": {"spreadsheetId": spreadsheet_id, "range": f"'{tab}'"}})
    values = data.get("values") or []
    header = [str(h) for h in values[0]] if values else []
    missing = [c for c in required if c not in header]
    if missing:
        raise ValueError(f"'{tab}' tab is missing column(s): {', '.join(missing)}")
    rows = []
    for raw in values[1:]:
        cells = [str(c) for c in raw] + [""] * (len(header) - len(raw))
        rows.append(dict(zip(header, cells, strict=False)))
    return rows


def load_employees(gl: GLClient, spreadsheet_id: str) -> list[Employee]:
    """The Employees from the 'Employees' tab."""
    rows = read_tab(gl, spreadsheet_id, EMPLOYEES_TAB, required=(NAME_COLUMN, EMAIL_COLUMN, GROUPS_COLUMN))
    return employees_from_rows(rows)


def load_recipient_mapping(gl: GLClient, spreadsheet_id: str) -> dict[str, list[str]]:
    """Each Employee email's Report Recipients, from the 'Master Data' tab."""
    rows = read_tab(gl, spreadsheet_id, RECIPIENTS_TAB, required=(EMPLOYEE_EMAIL_COLUMN, RECIPIENT_COLUMN))
    return recipients_from_rows(rows)
