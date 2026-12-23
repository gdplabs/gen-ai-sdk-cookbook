"""Evaluation of WR-Agent with gllm-evals.

Each case is its own test: an evaluation error fails it, a metric FAIL is xfail (reported). The accuracy test gates
on the selected cases. Each case's suite comes from its suite column or the assignment module, and which metrics score
a suite from evaluators.py.
Collecting the tests builds the judge (its key must be set) but calls neither the target nor the judge; the session
fixture runs both, on the selected cases only. tests/evals/README.md covers prerequisites, side effects, and outcomes.

Run:
    python -m pytest tests/evals/test_eval_wr_agent.py -k test_assignment   # no target or judge call
    python -m pytest tests/evals/test_eval_wr_agent.py -rxX -k <id>         # one case, no gate: target and judge run on it only
    python -m pytest tests/evals/test_eval_wr_agent.py -rxX -v              # every case, then the gate
`-rxX` shows the judge's reason for each XFAIL.
"""

import asyncio
from collections.abc import Iterator
from pathlib import Path
from typing import NamedTuple

import pytest
from evaluators import build_evaluators
from populate import (
    ANSWERS_PATH,
    TARGET_FIELDS,
    cleanup_after_scoring,
    load_cases,
    populate_testcases_from_wr_agent,
    report_suite_accuracy,
)
from wr_agent_assignment import CASE_EXPECT, suite_of

from gllm_evals import EvalSuite, evaluate_suites
from gllm_evals.evaluator.evaluator import BaseEvaluator
from gllm_evals.experiment_tracker import JSONExperimentTracker
from gllm_evals.types import EvaluatorOutput, LLMTestCase, MetricResult, SuiteExperimentResult

MIN_ACCURACY: float = 0.9  # default; change only with the user's approval
OUTPUT_DIR: Path = Path(__file__).resolve().parent / "results"

CASES: dict[str, LLMTestCase] = load_cases()
SUITE: dict[str, str | None] = {case_id: suite_of(case) for case_id, case in CASES.items()}
EVALUATORS: dict[str, list[BaseEvaluator]] = build_evaluators()  # an unknown quality fails collection


class GradedRun(NamedTuple):
    """The evaluate_suites result, each case's composite evaluator output, and the fields the target left empty."""

    result: SuiteExperimentResult | None
    rows: dict[str, EvaluatorOutput]
    target_gaps: dict[str, list[str]]


def missing_fields(case: LLMTestCase, suite: str, skip: set[str] = frozenset()) -> list[str]:
    """Fields the suite's metrics require but the case doesn't have."""
    metrics = EVALUATORS[suite][0].metrics
    return sorted({f for m in metrics for f in m.required_fields if f not in skip and getattr(case, f, None) is None})


def problem(case_id: str) -> str | None:
    """Why a case can't be judged, known before any call. None when it can."""
    suite = SUITE[case_id]
    if case_id not in CASE_EXPECT:
        return "no expected end state: add it to CASE_EXPECT"
    if suite not in EVALUATORS:
        return f"no suite (got {suite!r}): add an evaluator for it, or fix its suite"
    if missing := missing_fields(CASES[case_id], suite, TARGET_FIELDS):
        return f"missing fields {missing}: report them to the user, never fill them in"
    return None


@pytest.fixture(scope="session")
def evaluation(request: pytest.FixtureRequest) -> Iterator[GradedRun]:
    """Run the target on the selected cases, then score them in one evaluate_suites call, one suite per type.

    The selected cases are those of the selected `test_<target>_answer` tests, or every case when none is selected.
    Each run is recorded in `OUTPUT_DIR`. After the session, `cleanup_after_scoring` deletes what the target created.

    Yields:
        GradedRun: The evaluate_suites result, each case's composite evaluator output, and the target's gaps.
    """
    # Setup: the selected cases that can be judged.
    selected = {
        item.callspec.params["case_id"]
        for item in request.session.items
        if isinstance(item, pytest.Function) and item.originalname == "test_wr_agent_answer"
    } or set(CASES)
    cases = [case for case_id, case in CASES.items() if case_id in selected and problem(case_id) is None]

    # Run the target system on the selected cases.
    ran = {case.test_case_id: case for case in populate_testcases_from_wr_agent(cases, config=request.config)}
    try:
        # The target left a field empty: an evaluation error for that case, not for the whole run.
        target_gaps = {case_id: m for case_id, case in ran.items() if (m := missing_fields(case, SUITE[case_id]))}
        cases_by_suite: dict[str, list[LLMTestCase]] = {}
        for case_id, case in ran.items():
            if case_id not in target_gaps:
                cases_by_suite.setdefault(SUITE[case_id], []).append(case)
        if not cases_by_suite:
            yield GradedRun(result=None, rows={}, target_gaps=target_gaps)
            return

        # Score the cases in one evaluate_suites call, one suite per type.
        result: SuiteExperimentResult = asyncio.run(
            evaluate_suites(
                suites=[
                    EvalSuite(
                        name=suite,
                        data=suite_cases,
                        evaluators=EVALUATORS[suite],
                    )
                    for suite, suite_cases in cases_by_suite.items()
                ],
                experiment_tracker=JSONExperimentTracker(
                    project_name=ANSWERS_PATH.stem.replace("answers", "wr_agent"),
                    output_dir=str(OUTPUT_DIR),
                ),
            )
        )
        report_suite_accuracy(request.config, result)

        # Each case's single composite evaluator output, by test_case_id.
        rows: dict[str, EvaluatorOutput] = {
            case_id: output for case_id, outputs in result.results_by_id().items() for output in outputs.values()
        }
        yield GradedRun(result=result, rows=rows, target_gaps=target_gaps)
    finally:
        cleanup_after_scoring(list(ran.values()))  # after every test has read the scores


def test_assignment() -> None:
    """Every case can be judged.

    Condition:
        Every case of the dataset, before any target or judge call.

    Expected:
        Each case has a suite with metrics, and the fields those metrics need.
    """
    problems = {case_id: p for case_id in CASES if (p := problem(case_id))}
    assert not problems, problems


@pytest.mark.parametrize("case_id", list(CASES))
def test_wr_agent_answer(evaluation: GradedRun, case_id: str) -> None:
    """One case is scored.

    Condition:
        The target answers one case, and the judge scores it with its suite's composite evaluator.

    Expected:
        Every metric produces a score. A metric that fails makes the case XFAIL with the judge's reason.
    """
    if p := problem(case_id):
        pytest.fail(f"not evaluated, {p}")
    if case_id in evaluation.target_gaps:
        pytest.fail(f"evaluation errored, the target left {evaluation.target_gaps[case_id]} empty")

    output: EvaluatorOutput = evaluation.rows[case_id]
    errors = [output.error.message] if output.error is not None else []
    metrics: dict[str, MetricResult] = {
        name: m for name, m in (output.model_extra or {}).items() if isinstance(m, MetricResult)
    }
    errors.extend(f"{name}: {m.error.message}" for name, m in metrics.items() if m.error is not None)
    assert not errors, f"evaluation errored, not a verdict: {errors}"

    failed = {name: m.explanation for name, m in metrics.items() if m.error is None and not m.success}
    if failed:
        pytest.xfail(str(failed))


def test_wr_agent_accuracy(evaluation: GradedRun) -> None:
    """The selected cases pass the accuracy gate.

    Condition:
        The judge scores every selected case.

    Expected:
        At least `MIN_ACCURACY` of the cases pass their suite's composite evaluator.
    """
    assert not evaluation.target_gaps, f"the target left fields empty: {evaluation.target_gaps}"
    assert evaluation.rows, "no case could be evaluated: run -k test_assignment"
    accuracy = evaluation.result.run_aggregators_result["overall_accuracy"]
    assert accuracy >= MIN_ACCURACY, f"overall_accuracy={accuracy} < {MIN_ACCURACY}"
