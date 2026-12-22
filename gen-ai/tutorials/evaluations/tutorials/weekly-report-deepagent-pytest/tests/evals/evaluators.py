"""Which metrics score each suite of the WR-Agent eval.

The only place that builds metrics and evaluators. Every metric is a deterministic end-state check (metrics.py):
the outcomes are docs, emails and Master Report copies the code can read, so no judge is used. Reasons live in
evals_wr_agent.md and in `# why:` comments.
"""

from gllm_evals.evaluator.composite_evaluator import CompositeEvaluator
from gllm_evals.evaluator.evaluator import BaseEvaluator
from metrics import MasterReportMetric, NotificationEmailsMetric, ReportDocsMetric


def build_evaluators() -> dict[str, list[BaseEvaluator]]:
    """Map each suite to its one evaluator, built fresh on each call."""
    return {
        "create": [CompositeEvaluator(name="create", metrics=[ReportDocsMetric(), NotificationEmailsMetric()])],
        "remind": [CompositeEvaluator(name="remind", metrics=[NotificationEmailsMetric()])],
        "share": [CompositeEvaluator(name="share", metrics=[NotificationEmailsMetric(), MasterReportMetric()])],
    }
