# WR-Agent evaluations

`tests/evals` runs WR-Agent (`wr_agent/`) on each row of `data/data.jsonl` and scores the end state it leaves in
Google Drive, Docs and Gmail with gllm-evals. It is a pytest suite (`test_eval_wr_agent.py`): one test per row, plus an
accuracy gate (`MIN_ACCURACY` = 0.9). The metrics are deterministic code checks; no LLM judge is called.

> **Warning:** a run acts on the live Google test environment, as the Admin account in `WR_ADMIN_IDENTIFIER`:
> - **create** makes a new Weekly Report doc for each employee (a duplicate when one exists, README quirk 1) and
>   emails each employee;
> - **remind** emails reminders;
> - **share** copies the report into the employee's Master Report (again on every run, quirk 2) and emails the
>   employee and their Report Recipients (real addresses from the `Master Data` tab);
> - every run also emails an Error Log to `WR_ERROR_LOG_RECIPIENTS`.
>
> The case setups move duplicate reports to `Weekly Reports/_eval_archive`, append a sample paragraph to a report
> that must be filled, and copy the Template to replace a report that must be unfilled. Nothing is deleted.
> Each target call costs OpenRouter credits.

## Prerequisites

1. `uv sync` in the project root; the agent is `wr_agent/`, see the target's README.
2. `gllm-evals` (or `gllm-evals-binary`) 0.1.49 or later, `gl-connectors-sdk`.
3. These variables, the target's own (`.env.example` lists them). The eval reads the same account the target writes:

| Variable | Purpose |
|----------|---------|
| `GLCONN_BASE_URL`, `GLCONN_PAT` | GL Connectors endpoint and token: the target's calls and the eval's state reads |
| `WR_ADMIN_IDENTIFIER` | the Admin's Drive, Docs and Gmail account: reports, Master Reports and sent mail are read here |
| `WR_SHEETS_IDENTIFIER` | the Admin's Sheets integration: employee emails and Report Recipients |
| `WR_TEMPLATE_DOC_ID`, `WR_MASTER_FOLDER_ID`, `WR_DATA_SPREADSHEET_ID` | the Template, the "Weekly Reports" folder, the data sheet |
| `WR_ERROR_LOG_RECIPIENTS` | the target's Error Log recipients (not scored) |
| `DEEPAGENT_MODEL`, `OPENROUTER_API_KEY` | the target's model |

New to GL Connectors: [Credentials](https://gdplabs.gitbook.io/sdk/gl-connectors/sdk/api/credentials).

## Run the evals

Run from the project root, with `uv run` in front of each command.

```bash
python -m pytest tests/evals -k test_assignment             # no target call
python -m pytest tests/evals -rxX -v                        # every row, then the gate
python -m pytest tests/evals -rxX -k wr-02-remind-unfilled  # one row, no gate
DEEPAGENT_MODEL=openrouter:deepseek/deepseek-v4-flash-0731 \
  WR_ANSWERS_PATH=tests/evals/results/answers_weak.jsonl python -m pytest tests/evals -rxX -v
python tests/evals/calibrate.py calibration_tuning          # the calibration set (see evals_wr_agent.md)
```

Each answer, and the end state captured with it, is saved to `results/answers.jsonl` (or `WR_ANSWERS_PATH`) as soon as
it is captured. A row with a saved answer is never run again: re-running only re-scores, with no credentials, target or
`gl-connectors-sdk`. Delete a row (or the file) only when the target changed. Rows run in dataset order, one at a time,
because they share the two employees' reports. A row without a saved answer needs the prerequisites above; 
A bare `pytest` skips the evals. Scores and reasons go to `tests/evals/results/` (JSON experiment tracker).

## Cases and metrics

The `mode` column assigns each row to a suite. `wr_agent_assignment.py` holds each row's setup (`CASE_SETUP`) and
expected end state (`CASE_EXPECT`). `evaluators.py` and `metrics.py` define the metrics, and `evals_wr_agent.md`
records why and how they were calibrated.

| Suite | Metrics |
|-------|---------|
| `create` | `report_docs` (one new, editable report per employee in the week folder), `notification_emails` |
| `remind` | `notification_emails` (exactly the expected reminders, or none) |
| `share` | `notification_emails` (share or `[Unfilled]` email to the employee + Report Recipients), `master_report` |

## Results

| Outcome | Meaning |
|---------|---------|
| PASSED | Every metric of the suite scored 1: the end state matches the row's expectations, and nothing unexpected happened. |
| XFAIL | A metric scored 0. `-rxX` shows each problem (missing, duplicate or unexpected doc or email, wrong recipients). |
| FAILED (row) | Evaluation error: the setup, the target or a state read raised. Nothing is judged on an empty state. |
| `test_wr_agent_accuracy` FAILED | Fewer than 90% of the rows passed. |
