"""Run one request through the agent."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from langchain_core.messages import ToolMessage

from wr_agent.agent.builder import build_agent
from wr_agent.config import RUNS_DIR, WORKSPACE_DIR
from wr_agent.google.client import EFFECTS
from wr_agent.tools.weekly_report_orchestrator import employee_weekly_report_orchestrator

TOOL_NAME = employee_weekly_report_orchestrator.name
CALL_LOG = WORKSPACE_DIR / "calls.jsonl"


@dataclass(frozen=True)
class RunTrace:
    """The agent's final reply, plus the raw text every WR tool call returned (before the LLM reworded it)."""

    reply: str
    tool_outputs: list[str] = field(default_factory=list)


def _text(message: Any) -> str:
    content = getattr(message, "content", message)
    if isinstance(content, list):
        return "".join(part.get("text", "") if isinstance(part, dict) else str(part) for part in content)
    return str(content)


def wr_tool_outputs(messages: list[Any]) -> list[str]:
    """Raw results of the WR tool, in call order. Built-in deepagents tools (todos, files) are left out."""
    return [_text(m) for m in messages if isinstance(m, ToolMessage) and m.name == TOOL_NAME]


def run_with_trace(prompt: str) -> RunTrace:
    """Run one request and return the reply together with the raw tool outputs."""
    runs_before = set(RUNS_DIR.glob("*.md"))
    EFFECTS.clear()
    result = build_agent().invoke({"messages": [{"role": "user", "content": prompt}]})
    trace = RunTrace(reply=_text(result["messages"][-1]), tool_outputs=wr_tool_outputs(result["messages"]))
    tool_calls = [
        {"name": call["name"], "args": call["args"]}
        for message in result["messages"]
        for call in getattr(message, "tool_calls", None) or []
        if call["name"] == TOOL_NAME
    ]
    _log(prompt, trace, tool_calls, sorted(set(RUNS_DIR.glob("*.md")) - runs_before), list(EFFECTS))
    return trace


def _log(prompt: str, trace: RunTrace, tool_calls: list[dict], new_runs: list[Path], effects: list[dict]) -> None:
    """Append the call to CALL_LOG with the model, the WR tool calls, its run logs and writes (for the Harbor task)."""
    CALL_LOG.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "time": time.time(),
        "model": os.getenv("DEEPAGENT_MODEL", ""),
        "prompt": prompt,
        "reply": trace.reply,
        "tool_calls": tool_calls,
        "tool_outputs": trace.tool_outputs,
        "run_logs": [path.read_text("utf-8") for path in new_runs],
        "effects": effects,
    }
    with CALL_LOG.open("a") as log:
        log.write(json.dumps(entry, ensure_ascii=False) + "\n")


def run(prompt: str) -> str:
    """Run one request and return only the agent's final reply."""
    return run_with_trace(prompt).reply
