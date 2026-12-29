"""Employees, Groups and Report Recipients, parsed from Employee Directory rows (replaces CATAPA)."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from wr_agent.config import EMAIL_COLUMN, EMPLOYEE_EMAIL_COLUMN, GROUPS_COLUMN, NAME_COLUMN, RECIPIENT_COLUMN

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Employee:
    """One Employee from the Employee Directory."""

    name: str
    email: str
    groups: tuple[str, ...] = field(default_factory=tuple)


def employees_from_rows(rows: list[dict[str, str]]) -> list[Employee]:
    """Employees from the 'Employees' tab rows, in sheet order. Rows without a name or email are skipped."""
    employees = []
    for row in rows:
        name, email = row.get(NAME_COLUMN, "").strip(), row.get(EMAIL_COLUMN, "").strip()
        if not name or not email:
            continue
        groups = tuple(g.strip() for g in row.get(GROUPS_COLUMN, "").split(",") if g.strip())
        employees.append(Employee(name=name, email=email, groups=groups))
    return employees


def recipients_from_rows(rows: list[dict[str, str]]) -> dict[str, list[str]]:
    """Map each Employee email to their Report Recipients, from the 'Master Data' tab rows."""
    mapping: dict[str, list[str]] = {}
    for row in rows:
        employee_email = row.get(EMPLOYEE_EMAIL_COLUMN, "").strip()
        recipients = [e.strip() for e in row.get(RECIPIENT_COLUMN, "").split(",") if e.strip()]
        if employee_email and recipients:
            mapping[employee_email] = recipients
    return mapping


def filter_by_groups(employees: list[Employee], group_names: list[str]) -> list[Employee]:
    """Union of the named Groups, keeping directory order. No group names means every Employee."""
    if not group_names:
        return list(employees)
    known = {g for e in employees for g in e.groups}
    for name in group_names:
        if name not in known:
            logger.warning("Group '%s' not found in the Employee Directory, skipping", name)
    wanted = set(group_names)
    return [e for e in employees if wanted.intersection(e.groups)]
