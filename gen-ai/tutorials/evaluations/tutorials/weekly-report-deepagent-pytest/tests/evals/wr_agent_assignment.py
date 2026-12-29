"""Which suite each WR-Agent row belongs to, what state it needs before the run, and what end state it expects.

Definitions and reasons live in evals_wr_agent.md. The suite is the dataset's `mode` column (it agrees with each
row's input), so CASE_SUITE stays empty. The expectations restate each row's `expected_output` as checkable facts
(evals_wr_agent.md, "Expectations"); addresses and Report Recipients are read from the data sheet at run time.
"""

from gllm_evals.types import LLMTestCase

CASE_SUITE: dict[str, str] = {}  # the `mode` column names the suite
DEFAULT_SUITE: str | None = None
SUITES = ("create", "remind", "share")

# row -> setup (a case_setup() branch in populate.py): "report:<employee>:<filled|unfilled>" makes sure the
# employee has exactly one Weekly Report for the current Report Period, in that state, before the target runs.
CASE_SETUP: dict[str, str] = {
    "wr-02-remind-unfilled": "report:John Doe:unfilled",  # "John Doe's report for this week is still unfilled"
    "wr-03-remind-filled": "report:Jane Doe:filled",  # "Jane Doe's report for this week is already filled"
    "wr-04-share-filled": "report:Jane Doe:filled",  # "Jane Doe's filled report is added to the Master Report"
    "wr-05-share-unfilled": "report:John Doe:unfilled",  # "John Doe's report is unfilled"
}

# row -> the end state it expects. kinds: fill, reminder (to the employee); share, unfilled (to the employee and
# their Report Recipients). `docs`: a new current-period report per employee. `master`: one more copy of the
# report on top of the employee's Master Report. Anything not listed must not happen (no other WR email, no other
# new report, no other Master Report change).
CASE_EXPECT: dict[str, dict] = {
    "wr-01-create": {
        "docs": ["John Doe", "Jane Doe"],
        "emails": [("fill", "John Doe"), ("fill", "Jane Doe")],
        "master": [],
    },
    "wr-02-remind-unfilled": {"docs": [], "emails": [("reminder", "John Doe")], "master": []},
    "wr-03-remind-filled": {"docs": [], "emails": [], "master": []},
    "wr-04-share-filled": {"docs": [], "emails": [("share", "Jane Doe")], "master": ["Jane Doe"]},
    # The Master Report copy is derived from the README (share: "copy the report to the top of the Master
    # Report", and quirk 2: "unfilled reports are copied too"); expected_output does not mention it.
    "wr-05-share-unfilled": {"docs": [], "emails": [("unfilled", "John Doe")], "master": ["John Doe"]},
}

SUBJECTS = {  # wr_agent/core/email_templates.py
    "fill": "[Fill Weekly Report: {name}] {period}",
    "reminder": "[Reminder] [Fill Weekly Report: {name}] {period}",
    "share": "[Weekly Report: {name}] {period}",
    "unfilled": "[Unfilled] [Weekly Report: {name}] {period}",
}


def suite_of(case: LLMTestCase) -> str | None:
    """The row's suite: its `mode` column."""
    mode = getattr(case, "mode", None)
    return mode if mode in SUITES else None


def expected_state(case_id: str, period: str, employees: dict[str, str], recipients: dict[str, list[str]]) -> dict:
    """The row's expectations as concrete facts, with addresses from the data sheet.

    Raises:
        ValueError: If an expected employee is not in the Employees tab, or a share row's employee has no Report
            Recipients in the Master Data tab (the row's precondition does not hold).
    """
    spec = CASE_EXPECT[case_id]
    named = set(spec["docs"]) | {name for _, name in spec["emails"]} | set(spec["master"])
    if missing := named - set(employees):
        raise ValueError(f"{case_id}: not in the Employees tab: {sorted(missing)}")
    emails = []
    for kind, name in spec["emails"]:
        to = [employees[name]]
        if kind in ("share", "unfilled"):
            if not recipients.get(employees[name]):
                raise ValueError(f"{case_id}: {name} has no Report Recipients in the Master Data tab")
            to = recipients[employees[name]] + to
        emails.append(
            {"kind": kind, "employee": name, "subject": SUBJECTS[kind].format(name=name, period=period),
             "to": sorted({e.lower() for e in to})}
        )
    return {
        "period": period,
        "employees": employees,
        "docs": [{"employee": n, "title": f"[Weekly Report: {n}] {period}", "writer": employees[n]} for n in spec["docs"]],
        "emails": emails,
        "master": list(spec["master"]),
    }
