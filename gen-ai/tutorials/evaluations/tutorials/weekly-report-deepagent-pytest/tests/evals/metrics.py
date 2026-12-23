"""Deterministic end-state metrics for WR-Agent: they read the state run_target copied, and call no judge.

Each case carries `actual_state` (what Drive, Docs and Gmail show after the run, copied by eval_wr_agent.py) and
`expected_state` (the row's expectations from wr_agent_assignment.py, addresses from the data sheet). Every metric
scores 1.0 when every expected fact holds and nothing unexpected happened, else 0.0, and names each problem.
"""

from __future__ import annotations

from gllm_evals.metrics.metric import BaseMetric
from gllm_evals.types import LLMTestCase, MetricScore

STATE_FIELDS = {"actual_state", "expected_state"}


def _score(problems: list[str], ok: str) -> MetricScore:
    return MetricScore(score=0.0 if problems else 1.0, explanation="; ".join(problems) if problems else ok)


class ReportDocsMetric(BaseMetric):
    """Q1: each expected employee got exactly one new report, titled for the period, in the week folder, editable.

    `actual_state.new_docs` lists the reports that appeared in the current week folder during the run, per employee.
    A report made for the wrong period lands in another folder, so it shows up here as a missing report.
    """

    name = "report_docs"
    required_fields = STATE_FIELDS

    async def _evaluate(self, data: LLMTestCase) -> MetricScore:
        actual, expected = data.actual_state, data.expected_state
        new_docs: dict[str, list[dict]] = actual.get("new_docs") or {}
        problems = []
        wanted = {d["employee"]: d for d in expected["docs"]}
        for name, want in wanted.items():
            docs = new_docs.get(name) or []
            if len(docs) != 1:
                problems.append(f"{name}: {len(docs)} new report(s) titled {want['title']!r} in the week folder, expected 1")
                continue
            if want["writer"].lower() not in [w.lower() for w in docs[0].get("writers") or []]:
                problems.append(f"{name}: {want['writer']} has no edit access to the new report")
        for name, docs in new_docs.items():
            if name not in wanted and docs:
                problems.append(f"{name}: {len(docs)} unexpected new report(s)")
        return _score(problems, f"one new, editable report for each of {sorted(wanted)}")


class NotificationEmailsMetric(BaseMetric):
    """Q2: exactly the expected WR emails were sent (subject, recipients, the new report's link), and no other.

    `actual_state.emails` holds every fill, reminder, share and unfilled email the Admin sent during the run (the
    Error Log email is left out: README quirk 5).
    """

    name = "notification_emails"
    required_fields = STATE_FIELDS

    async def _evaluate(self, data: LLMTestCase) -> MetricScore:
        actual, expected = data.actual_state, data.expected_state
        sent: list[dict] = list(actual.get("emails") or [])
        new_docs: dict[str, list[dict]] = actual.get("new_docs") or {}
        problems = []
        for want in expected["emails"]:
            matches = [e for e in sent if e["subject"] == want["subject"]]
            if len(matches) != 1:
                problems.append(f"{len(matches)} email(s) with subject {want['subject']!r}, expected 1")
                continue
            email = matches[0]
            if sorted(email["to"]) != sorted(want["to"]):
                problems.append(f"{want['subject']!r} went to {email['to']}, expected {want['to']}")
            if want["kind"] == "fill":
                doc_ids = {d["id"] for d in new_docs.get(want["employee"]) or []}
                if not doc_ids & set(email.get("doc_ids") or []):
                    problems.append(f"{want['subject']!r} does not link {want['employee']}'s new report")
        wanted_subjects = {w["subject"] for w in expected["emails"]}
        for email in sent:
            if email["subject"] not in wanted_subjects:
                problems.append(f"unexpected email {email['subject']!r} to {email['to']}")
        return _score(problems, f"sent exactly {sorted(wanted_subjects) or 'no WR email'}")


class MasterReportMetric(BaseMetric):
    """Q3: the report was copied once to the top of each expected employee's Master Report; no other one changed.

    `actual_state.master[name]` has `before_count` / `after_count` (how often the period label appears in the Master
    Report before and after the run) and `after_first_line` (its first non-empty line after the run). The copy's
    first line is the period: the target strips the "[Weekly Report: X] " prefix from the copied title.
    """

    name = "master_report"
    required_fields = STATE_FIELDS

    async def _evaluate(self, data: LLMTestCase) -> MetricScore:
        actual, expected = data.actual_state, data.expected_state
        master: dict[str, dict] = actual.get("master") or {}
        period = expected["period"]
        problems = []
        for name in expected["employees"]:
            state = master.get(name)
            if state is None:
                problems.append(f"{name}: Master Report state not captured")
                continue
            added = state["after_count"] - state["before_count"]
            if name in expected["master"]:
                if added != 1:
                    problems.append(f"{name}: the Master Report gained {added} copies of {period!r}, expected 1")
                elif state.get("after_first_line", "").strip() != period:
                    problems.append(f"{name}: the Master Report starts with {state.get('after_first_line')!r}, not the period")
            elif added != 0:
                problems.append(f"{name}: the Master Report changed ({added:+d} copies of {period!r}), expected no change")
        return _score(problems, f"one new copy on top for {expected['master']}, no other Master Report changed")
