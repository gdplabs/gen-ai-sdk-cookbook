"""Build the deep agent: one deterministic tool, planning, run logs on disk, and fixed rules as the system prompt."""

from __future__ import annotations

from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend

from wr_agent.agent.prompt import SYSTEM_PROMPT
from wr_agent.config import RUNS_DIR, WORKSPACE_DIR, Settings
from wr_agent.tools.weekly_report_orchestrator import employee_weekly_report_orchestrator


def build_agent():
    """Create the agent.

    The file tools only see ``workspace/`` (run logs), never the project root, so the agent can't read ``.env``.
    It runs unattended: no step waits for a human.
    """
    RUNS_DIR.mkdir(parents=True, exist_ok=True)  # the backend root must exist even before the first run
    return create_deep_agent(
        model=Settings.from_env().model, # openrouter:deepseek/deepseek-v4.1-flash-1017
        tools=[employee_weekly_report_orchestrator],
        system_prompt=SYSTEM_PROMPT,
        backend=FilesystemBackend(root_dir=WORKSPACE_DIR, virtual_mode=True),
        name="weekly_report_orchestrator",
        # middleware=[PrivacyMiddleware(...)]
    )
