"""Everything that touches WR-Agent in the pytest suite: load the cases, set up state, run the target, report progress.

Loading the cases calls nothing, so collecting the tests costs nothing. Every target call costs money and changes the
live Google test environment, so each answer is saved to ANSWERS_PATH the moment it is captured and reused on later
runs: a row with a saved answer is never run again. Delete a row (or the file) only when the target changed. Rows run
in dataset order, one at a time, because they share the same two employees and their reports.

`gl_connectors_state` and the target are imported only when a row runs, so scoring saved answers needs neither.
"""

import json
import os
import time
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager, nullcontext
from pathlib import Path
from typing import Any

import pytest
from wr_agent_assignment import CASE_SETUP, expected_state

from gllm_evals.dataset.dict_dataset import DictDataset
from gllm_evals.types import LLMTestCase, SuiteExperimentResult

HERE = Path(__file__).resolve().parent
DATASET_PATH: Path = HERE.parents[1] / "data" / "data.jsonl"
TARGET_FIELDS: set[str] = {
    "actual_output", "actual_state", "expected_state", "tool_outputs", "tool_calls", "model", "usage",
}
ANSWERS_PATH: Path = Path(os.getenv("WR_ANSWERS_PATH") or HERE / "results" / "answers.jsonl").resolve()
CALL_LOG: Path = HERE.parents[1] / "workspace" / "calls.jsonl"  # the target's own call log (wr_agent/agent/runner.py)
FILL_TEXT = (
    "\nSample entry: closed the quarterly access review, fixed two reported onboarding bugs, paired with the data "
    "team on the weekly metrics export, wrote the runbook for the reminder job, and prepared next week's sprint "
    "plan with the product owner. Blockers: none. Next: release the reporting dashboard and review open tickets.\n"
)
EMAIL_SETTLE_SECONDS = 15  # Gmail search can lag a few seconds behind a send
EMAIL_WAIT_LIMIT = 120

EMAIL_SETTLE_SECONDS = 15  # Gmail search can lag a few seconds behind a send
EMAIL_WAIT_LIMIT = 120


def _fresh_report(name: str, period: str, folder: str) -> str:
    import gl_connectors_state as state

    title = state.report_title(name, period)
    doc_id = state.copy_template(title, folder)
    state.insert_heading(doc_id, title)
    return doc_id


def ensure_report(name: str, wanted: str, period: str) -> None:
    """Leave exactly one current-period report for `name` in the week folder, filled or unfilled as asked.

    Extra reports (duplicates from earlier create runs, README quirk 1) are moved to `_eval_archive`, never deleted.

    Raises:
        state.StateReadError: If the report could not be brought into the wanted state.
    """
    import gl_connectors_state as state

    folder = state.week_folder_id(period, create=True)
    docs = state.report_docs(name, period)
    for extra in docs[:-1]:  # keep the newest
        state.move_to_archive(extra["id"], folder)
    doc_id = docs[-1]["id"] if docs else _fresh_report(name, period, folder)
    similarity = state.similarity_to_template(doc_id)
    if wanted == "filled" and similarity >= 0.8:  # noqa: PLR2004
        state.append_text(doc_id, FILL_TEXT)
        similarity = state.similarity_to_template(doc_id)
    elif wanted == "unfilled" and similarity < 0.99:  # noqa: PLR2004
        state.move_to_archive(doc_id, folder)
        doc_id = _fresh_report(name, period, folder)
        similarity = state.similarity_to_template(doc_id)
    ok = similarity < 0.8 if wanted == "filled" else similarity >= 0.99  # noqa: PLR2004
    if not ok or len(state.report_docs(name, period)) != 1:
        raise state.StateReadError(f"setup: {name}'s report is not uniquely {wanted} (similarity {similarity:.2f})")


def case_setup(case: LLMTestCase) -> AbstractContextManager[None]:
    """Per case: create the state the case needs before the target runs.

    Raises:
        ValueError: If the case names a setup with no branch here.
    """
    match (CASE_SETUP.get(case.test_case_id) or "").split(":"):
        case [""]:
            return nullcontext()
        case ["report", name, ("filled" | "unfilled") as wanted]:
            import gl_connectors_state as state

            ensure_report(name, wanted, state.current_period_label())
            return nullcontext()  # no teardown: the next case's setup re-checks the state it needs
        case _:
            raise ValueError(f"{case.test_case_id}: unknown setup {CASE_SETUP[case.test_case_id]!r}")


def load_cases() -> dict[str, LLMTestCase]:
    """The dataset's cases by `test_case_id`. No target call.

    The id comes from the dataset's id column, else gllm-evals' automatic id (a hash of the question fields), set on
    the case in memory so pytest names each test before evaluate_suites runs.

    Raises:
        ValueError: If two rows share an id: a data error to report to the user.
    """
    # or from_csv / from_gsheets; drop id_column when the dataset has no id column
    # (id_column needs gllm-evals >= 0.1.49)
    cases = DictDataset.from_jsonl(str(DATASET_PATH), id_column="id").load()
    by_id: dict[str, LLMTestCase] = {}
    for case in cases:
        key = case.test_case_id or case.auto_test_case_id()
        by_id[key] = case.model_copy(update={"test_case_id": key})
    if len(by_id) != len(cases):
        raise ValueError(f"{DATASET_PATH.name}: two rows share an id")
    return by_id


@contextmanager
def deployed_target() -> Iterator[None]:
    """The target runs in-process; nothing to deploy."""
    yield


def _snapshot(period: str, names: list[str]) -> dict:
    import gl_connectors_state as state

    docs = {n: state.report_docs(n, period) for n in names}
    master = {}
    for n in names:
        master_id = state.master_doc_id(n)
        text = state.doc_text(master_id) if master_id else ""
        lines = [line for line in text.split("\n") if line.strip()]
        master[n] = {"id": master_id, "count": text.count(period), "first_line": lines[0] if lines else ""}
    return {"docs": docs, "master": master}


def _wait_for_emails(started: float) -> list[dict]:
    """Read the run's WR emails once Gmail has settled: the same result twice, at least 15 s after the run."""
    import gl_connectors_state as state

    time.sleep(EMAIL_SETTLE_SECONDS)
    deadline = time.time() + EMAIL_WAIT_LIMIT
    previous = None
    while True:
        current = (state.sent_wr_emails(started), state.error_log_count(started))
        if current == previous or time.time() > deadline:
            return current[0]
        previous = current
        time.sleep(10)


def _last_call_log_entry(prompt: str) -> dict:
    if not CALL_LOG.exists():
        return {}
    for line in reversed(CALL_LOG.read_text("utf-8").splitlines()):
        entry = json.loads(line)
        if entry.get("prompt") == prompt:
            return entry
    return {}


def run_target(case: LLMTestCase) -> LLMTestCase:
    """Run WR-Agent on the row's prompt and copy the end state it left into `actual_state`.

    Read before and after the run: the employees' current-period reports, their Master Reports, and every WR email
    the Admin sent during the run. `expected_state` holds the row's expectations with the sheet's addresses.
    """
    import gl_connectors_state as state
    from langchain_core.callbacks import get_usage_metadata_callback
    from wr_agent.agent.runner import run_with_trace  # the README's entry point for an eval's run_target

    period = state.current_period_label()
    employees, recipients = state.employees(), state.recipients()
    expected = expected_state(case.test_case_id, period, employees, recipients)
    names = list(employees)
    before = _snapshot(period, names)
    started = time.time()
    with get_usage_metadata_callback() as usage:
        trace = run_with_trace(case.input)
    emails = _wait_for_emails(started)
    after = _snapshot(period, names)
    if state.current_period_label() != period:
        raise state.StateReadError("the Report Period changed during the run; re-run this case")
    old_ids = {n: {d["id"] for d in before["docs"][n]} for n in names}
    actual = {
        "period": period,
        "run_started": started,
        "emails": emails,
        "new_docs": {n: [d for d in after["docs"][n] if d["id"] not in old_ids[n]] for n in names},
        "master": {
            n: {
                "before_count": before["master"][n]["count"],
                "after_count": after["master"][n]["count"],
                "after_first_line": after["master"][n]["first_line"],
            }
            for n in names
        },
    }
    log = _last_call_log_entry(case.input)
    return case.model_copy(
        update={
            "actual_output": trace.reply,
            "actual_state": actual,
            "expected_state": expected,
            "tool_outputs": trace.tool_outputs,
            "tool_calls": log.get("tool_calls"),
            "model": log.get("model"),
            "usage": {model: dict(u) for model, u in usage.usage_metadata.items()},
        }
    )


def cleanup_after_scoring(cases: list[LLMTestCase]) -> None:
    """Nothing: the state is copied into the cases, and later rows build on the reports earlier rows created."""


def populate_testcases_from_wr_agent(cases: list[LLMTestCase], *, config: pytest.Config) -> list[LLMTestCase]:
    """Run the target on each case, inside `deployed_target()` and each case's `case_setup()`.

    If the target leaves state to capture (emails, docs), read it in `run_target`, inside the case's setup: copy small
    state into a typed field, or, for big state, save its id for the metric to read and delete it in
    `cleanup_after_scoring`. Record a failed read on the case, so its metrics report an evaluation error instead of
    judging an empty state. A case whose setup or target run raises is kept unfilled, so only that case errors.
    A case with a saved answer reuses it; a new answer is saved.
    """
    saved = _saved_answers(config) if TARGET_FIELDS else {}
    reused = 0
    populated: list[LLMTestCase] = []
    with deployed_target():
        for number, case in enumerate(cases, 1):
            if case.test_case_id in saved:
                populated.append(LLMTestCase.model_validate({**case.model_dump(), **saved[case.test_case_id]}))
                reused += 1
                continue
            _report(config, f"[{number}/{len(cases)}] {case.test_case_id}: running")
            try:
                with case_setup(case):
                    filled = run_target(case)
            except Exception as error:  # noqa: BLE001 - one failing case must not error the whole run
                _report(config, f"[{number}/{len(cases)}] {case.test_case_id}: setup or target raised {error!r}")
                populated.append(case.model_copy(update=dict.fromkeys(TARGET_FIELDS)))  # clear a recorded answer
                continue
            populated.append(filled)
            if TARGET_FIELDS:
                _save_answer(filled)
    if TARGET_FIELDS:
        _report(config, f"reused {reused}/{len(cases)} target answers from {ANSWERS_PATH}")
    return populated


def _saved_answers(config: pytest.Config) -> dict[str, dict]:
    """Saved target answers (TARGET_FIELDS) by case id; none when the file is absent."""
    if not ANSWERS_PATH.exists():
        return {}
    saved = {}
    with ANSWERS_PATH.open("rb") as file:
        for number, line in enumerate(file, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except (json.JSONDecodeError, UnicodeDecodeError):
                _report(config, f"{ANSWERS_PATH}:{number}: skipped an invalid saved answer")
                continue
            if not isinstance(row, dict) or not isinstance(row.get("id"), str):
                _report(config, f"{ANSWERS_PATH}:{number}: skipped a saved answer without a case id")
                continue
            saved[row.pop("id")] = row
    return saved


def _save_answer(case: LLMTestCase) -> None:
    """Append the case's target answer, for later runs to reuse."""
    ANSWERS_PATH.parent.mkdir(parents=True, exist_ok=True)
    row = {"id": case.test_case_id, **case.model_dump(mode="json", include=TARGET_FIELDS)}
    with ANSWERS_PATH.open("a+b") as file:
        if file.tell():
            file.seek(-1, 2)
            if file.read(1) != b"\n":
                file.write(b"\n")
        file.write((json.dumps(row, ensure_ascii=False) + "\n").encode("utf-8"))


def report_suite_accuracy(config: pytest.Config, result: SuiteExperimentResult) -> None:
    """Show each suite's accuracy, since the overall gate can hide one weak suite."""
    for name, suite in result.suites.items():
        _report(config, f"{name}: accuracy {suite.run_aggregators_result['accuracy']}")


def _report(config: pytest.Config, line: str) -> None:
    """Write a progress line to the terminal while pytest captures the fixture's output."""
    capture: Any = config.pluginmanager.getplugin("capturemanager")
    terminal: Any = config.pluginmanager.getplugin("terminalreporter")
    with capture.global_and_fixture_disabled():
        terminal.write_line(f"[evals] {line}")
