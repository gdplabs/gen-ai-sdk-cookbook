"""Report Period: a Sunday-Saturday week in Asia/Jakarta (same rules as the original agent)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from wr_agent.config import REPORT_LABEL, TIMEZONE

SATURDAY = 5


@dataclass(frozen=True)
class ReportPeriod:
    """One Report Period (Sunday 00:00 to Saturday 23:59:59, Asia/Jakarta)."""

    start: datetime
    end: datetime

    @property
    def label(self) -> str:
        """Human form used in titles, subjects and folder names, e.g. '18 October 2026 - 24 October 2026'."""
        return f"{self.start.strftime('%d %B %Y')} - {self.end.strftime('%d %B %Y')}"

    @property
    def year_folder(self) -> str:
        """The year folder name, e.g. '2026'."""
        return str(self.start.year)

    @property
    def month_folder(self) -> str:
        """The month folder name, e.g. 'November'."""
        return self.start.strftime("%B")


def report_period(next_period: bool = False, prev_weeks: int = 0, now: datetime | None = None) -> ReportPeriod:
    """Return the current (or next) Report Period.

    The period ends on the coming Saturday (today, if today is Saturday). ``next_period`` moves to the
    following Sunday-Saturday; ``prev_weeks`` shifts back by whole weeks (negative shifts forward).
    """
    tz = ZoneInfo(TIMEZONE)
    now = now.astimezone(tz) if now else datetime.now(tz)
    target_date = now.date() + timedelta(days=(SATURDAY - now.weekday()) % 7)

    if next_period:
        start = datetime.combine(target_date + timedelta(days=1), time.min, tzinfo=tz)
        end = start + timedelta(days=6, hours=23, minutes=59, seconds=59, microseconds=999999)
    else:
        end = datetime.combine(target_date, time.max, tzinfo=tz)
        start = datetime.combine(end.date() - timedelta(days=6), time.min, tzinfo=tz)

    if prev_weeks:
        shift = timedelta(weeks=prev_weeks)
        start, end = start - shift, end - shift
    return ReportPeriod(start=start, end=end)


def report_title(name: str, period: ReportPeriod) -> str:
    """Title of an Employee's Weekly Report: '[Weekly Report: {name}] {period}'."""
    return f"[{REPORT_LABEL}: {name}] {period.label}"
