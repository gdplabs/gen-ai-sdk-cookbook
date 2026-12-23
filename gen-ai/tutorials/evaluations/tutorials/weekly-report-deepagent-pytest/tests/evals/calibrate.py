"""Score the WR-Agent calibration set with evaluate_suites and print TPR and TNR per suite. No pass/fail gate.

Run: `python tests/evals/calibrate.py [calibration_tuning | calibration_test]` (no argument: every row).
"""

import asyncio
import json
import sys
from pathlib import Path

from dotenv import load_dotenv
from evaluators import build_evaluators

from gllm_evals import EvalSuite, evaluate_suites
from gllm_evals.aggregation import true_negative_rate, true_positive_rate
from gllm_evals.experiment_tracker import JSONExperimentTracker
from gllm_evals.types import LLMTestCase
from gllm_evals.utils.shared_functionality import is_errored_row

SET_PATH: Path = Path(__file__).resolve().parent / "calibration" / "calibration_set.jsonl"
OUTPUT_DIR: Path = Path(__file__).resolve().parent / "calibration" / "runs"
OWN_FIELDS = {
    "id",
    "test_case_id",
    "suite_name",
    "split",
    "source",
    "agent_label",
    "sme_label",
    "label",
    "reason",
    "set_version",
}
LABEL_MAP = {"PASS": True, "FAIL": False, "TRUE": True, "FALSE": False}  # + confirmed words, e.g. "GOOD": True


def label_column(row: dict) -> str:
    """The column the row's label comes from: `sme_label` wins; `agent_label` counts only where it is empty."""
    sme_label = row.get("sme_label")
    return "sme_label" if sme_label is not None and str(sme_label).strip() else "agent_label"


def to_case(row: dict) -> LLMTestCase:
    """The row as a test case, its PASS / FAIL label as gllm-evals' `label` (True / False)."""
    label = row.get(label_column(row))
    if label is not None:
        key = str(label).strip().upper()
        if key not in LABEL_MAP:
            raise ValueError(
                f"row {row['id']}: {label_column(row)} {label!r} is not PASS or FAIL; ask the user how to map it "
                "(e.g. Good → PASS, Bad → FAIL) and add it to LABEL_MAP"
            )
        label = LABEL_MAP[key]
    fields = {key: value for key, value in row.items() if key not in OWN_FIELDS}
    return LLMTestCase(**fields, test_case_id=row["id"], label=label)  # gllm-evals' aggregators read `label`


async def main(split: str | None) -> None:
    """Score the rows of one split (or all), each suite with its evaluator, and print the rates and verdicts."""
    evaluators = build_evaluators()
    rows = [json.loads(line) for line in SET_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]
    cases_by_suite: dict[str, list[LLMTestCase]] = {}
    labels: dict[tuple[str, str], str] = {}
    words = {True: "PASS", False: "FAIL", None: "none"}
    for row in rows:
        if split is None or row["split"] == split:
            suite = row["suite_name"]
            case = to_case(row)
            cases_by_suite.setdefault(suite, []).append(case)
            labels[suite, case.test_case_id] = f"{label_column(row)} {words[case.label]}"

    result = await evaluate_suites(
        suites=[
            EvalSuite(name=suite, data=cases, evaluators=evaluators[suite]) for suite, cases in cases_by_suite.items()
        ],
        run_aggregators=[true_positive_rate, true_negative_rate],
        experiment_tracker=JSONExperimentTracker(project_name="calibration", output_dir=str(OUTPUT_DIR)),
    )
    for name, suite in result.suites.items():
        print(f"{name}: {suite.run_aggregators_result}")
        for case_id, outputs in suite.results_by_id().items():
            output = next(iter(outputs.values()))
            verdict = "ERROR" if is_errored_row(output) else ("PASS" if output.aggregate_success else "FAIL")
            print(f"  {case_id}: {labels[name, case_id]}, judge {verdict}")
    print(f"verdicts and reasons: {result.experiment_uris.run_uri}")


if __name__ == "__main__":
    load_dotenv()
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else None))
