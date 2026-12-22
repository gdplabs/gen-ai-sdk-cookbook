"""Mode and RunRequest: what one run of the tool is asked to do. Parameters and defaults match the original."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from pydantic import BaseModel, Field


class Mode(str, Enum):
    """The tool's execution modes."""

    CREATE = "create"
    REMIND = "remind"
    SHARE = "share"
    ASK_DATE = "ask_date"

    @property
    def labels(self) -> ModeLabels:
        """The summary and Error Log titles for this mode."""
        return MODE_LABELS[self]


@dataclass(frozen=True)
class ModeLabels:
    """The titles a mode uses in its summary and Error Log."""

    summary: str  # "=== {summary} Summary ===" in the tool's result
    error_log: str  # "Error Log Report - {error_log}" email subject and title


# ASK_DATE processes no Employees, so it has no summary and no Error Log.
MODE_LABELS = {
    Mode.CREATE: ModeLabels(summary="Report Creation", error_log="Weekly Report Creation"),
    Mode.REMIND: ModeLabels(summary="Reminder Sending", error_log="Weekly Report Reminder"),
    Mode.SHARE: ModeLabels(summary="Report Distribution", error_log="Weekly Report Distribution"),
}


class RunRequest(BaseModel):
    """The tool's input schema (descriptions are what the LLM reads)."""

    mode: Mode = Field(
        ...,
        description=(
            "Execution mode: 'create' to distribute templates, "
            "'remind' to send reminders, 'share' to distribute reports, "
            "'ask_date' to return the report period for confirmation"
        ),
    )
    group_names: list[str] = Field(
        default_factory=list,
        description=(
            "Optional list of employee group names to process (e.g., ['all_employees']). "
            "If empty, processes every employee in the Employee Directory."
        ),
    )
    employee_names: list[str] | None = Field(
        default=None,
        description="Optional list of specific employee names to process. If provided, only these employees run.",
    )
    skip_employees: list[str] | None = Field(
        default=None, description="Optional list of employee names to skip during processing"
    )
    max_workers: int = Field(
        default=4, ge=1, le=20, description="Maximum number of parallel workers for processing employees"
    )
    next_period: bool = Field(
        default=True,
        description=(
            "If True, creates report for the next period. If False, creates for current period. "
            "Only applies to 'create' mode. Ignored for 'remind' and 'share' modes."
        ),
    )
    prev_weeks: int = Field(
        default=0, description="Number of weeks to shift the period back. Negative values shift forward."
    )

    @property
    def uses_next_period(self) -> bool:
        """next_period only applies to create (and ask_date); remind and share always use the current week."""
        return self.next_period and self.mode in (Mode.CREATE, Mode.ASK_DATE)
