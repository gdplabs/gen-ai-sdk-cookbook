"""The single tool the agent can call. Name, parameters and description match the original WR-Agent."""

from __future__ import annotations

from langchain_core.tools import tool

from wr_agent.core.run_request import RunRequest
from wr_agent.workflows.batch_run import run_orchestrator


@tool("employee_weekly_report_orchestrator", args_schema=RunRequest)
def employee_weekly_report_orchestrator(**request) -> str:
    """Orchestrate batch processing of employees for weekly report operations.

    Reads employees from the Employee Directory sheet, applies group, name and skip filters, and runs the
    mode for each employee in parallel. Use 'create' mode to distribute new report templates, 'remind' mode to
    send reminders to employees with unfilled reports, 'share' mode to compile and distribute completed reports
    to stakeholders, or 'ask_date' mode to return the report period for confirmation.
    """
    return run_orchestrator(RunRequest(**request))
