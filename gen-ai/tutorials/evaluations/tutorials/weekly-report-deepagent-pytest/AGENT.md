# WR-Agent (DeepAgent version)

The Weekly Report agent rebuilt with LangChain [`deepagents`](https://github.com/langchain-ai/deepagents). It
creates each employee's weekly report, reminds them to fill it, and shares it with their report recipients.
There is no CATAPA: everything goes through GL Connectors (Google Drive, Docs, Gmail, Sheets).

Original: `weekly_report_orchestrator` (glaip_sdk + CATAPA). Subjects, email bodies, doc titles, the period
format, the summary text and the tool's name and parameters are identical to the original, so existing WR eval
datasets apply unchanged.

## Run

The agent runs unattended: it never stops to ask for approval. See
[Writing prompts](#writing-prompts) for parameters and example prompts.

From Python (this is the entry point an eval's `run_target` should call):

```python
from wr_agent.agent.runner import run
reply = run("Run employee_weekly_report_orchestrator with mode='share', group_names=['all_employees'].")
```

`reply` is only the agent's summary. The real outcome is the state it leaves in Gmail, Docs and Sheets.
`run_with_trace(prompt)` (same module) also returns `tool_outputs`: the tool's raw result text, before the LLM
rewords it.

Every call is logged to `workspace/calls.jsonl` with its model (`DEEPAGENT_MODEL`), the reply, the tool
calls and their outputs, and the run logs it wrote.

## Writing prompts

The agent has one tool, `employee_weekly_report_orchestrator`. The most reliable prompt names that tool, the
mode, and every parameter explicitly, so the model has nothing to guess:

```text
Run employee_weekly_report_orchestrator with mode='<mode>', <param>=<value>, ... Do not ask for confirmation.
```

- Write values as Python literals: lists in brackets with quotes (`group_names=['all_employees']`), booleans as
  `True` / `False`, numbers bare (`prev_weeks=1`).
- Group names must match the `Groups` column of the `Employees` sheet tab, and employee names must match its
  `Name` column exactly (`skip_employees=['John Doe']`).
- End with "Do not ask for confirmation." The agent is told to act immediately, and saying so removes doubt.
- This is the same shape the WR eval datasets use, so a prompt that works here works there.

| Parameter | Meaning | Default |
|---|---|---|
| `mode` | `'create'`, `'remind'`, `'share'` or `'ask_date'` (required) | |
| `group_names` | Groups to process; an empty list means every Employee in the sheet | `[]` |
| `employee_names` | only these Employees (applied after `group_names`) | `None` |
| `skip_employees` | leave these Employees out | `None` |
| `next_period` | create only: `True` = next week's report, `False` = this week's | `True` |
| `prev_weeks` | shift the Report Period back N weeks (negative = forward) | `0` |
| `max_workers` | Employees processed in parallel (1-20) | `4` |

**CREATE**: make each Employee's Weekly Report and email them the link. Defaults to **next** week's Report
Period; say `next_period=False` for this week. Running it twice for the same week makes duplicate docs (a kept
quirk), so check with ask_date first if unsure.

```text
Run employee_weekly_report_orchestrator with mode='create', group_names=['all_employees'], next_period=False. Do not ask for confirmation.
Run employee_weekly_report_orchestrator with mode='create', group_names=['all_employees'], skip_employees=['John Doe'], next_period=True. Do not ask for confirmation.
```

**REMIND**: email Employees whose current Weekly Report is still unfilled. Always uses the **current** Report
Period (`next_period` is ignored). Employees whose report is filled get no email.

```text
Run employee_weekly_report_orchestrator with mode='remind', group_names=['all_employees']. Do not ask for confirmation.
Run employee_weekly_report_orchestrator with mode='remind', employee_names=['John Doe']. Do not ask for confirmation.
```

**SHARE**: send each Weekly Report to the Employee's Report Recipients. Always uses the **current** Report
Period. Recipients come from the `Master Data` sheet tab, and Employees without a mapping are skipped. An
unfilled report goes out as "[Unfilled] ..." instead. Re-running adds the report to the Master Report again (a
kept quirk).

```text
Run employee_weekly_report_orchestrator with mode='share', group_names=['all_employees']. Do not ask for confirmation.
Run employee_weekly_report_orchestrator with mode='share', group_names=['all_employees'], prev_weeks=1. Do not ask for confirmation.
```

**ASK_DATE**: show which Report Period a run would use (no emails, no docs).

```text
Run employee_weekly_report_orchestrator with mode='ask_date', next_period=False.
```

**Several steps in one prompt**: the agent plans multi-step requests and calls the tool once per step, in order.

```text
First run employee_weekly_report_orchestrator with mode='create', group_names=['all_employees'], next_period=False, then run it with mode='remind', group_names=['all_employees']. Do not ask for confirmation.
```

**Past runs**: every run is logged under `workspace/runs/`, and you can ask about them without re-running
anything.

```text
Which employees failed in the latest share run?
```

## Layout

```
wr_agent/
├── config.py                settings from .env
├── agent/                   prompt.py (system prompt), builder.py (create_deep_agent), runner.py (run one prompt)
├── tools/                   weekly_report_orchestrator.py: the tool the LLM calls
├── workflows/               batch_run.py (filter, parallel run, Error Log, summary, run log),
│                            create_report.py, send_reminder.py, share_report.py, context.py
├── core/                    no network: run_request.py (Mode, RunRequest), period.py, directory.py,
│                            email_templates.py
└── google/                  GL Connectors: client.py, drive.py, docs.py, gmail.py, sheets.py
workspace/                   runs/ (run logs, not committed)
```

## How it works

- **Agent** (`wr_agent/agent/`): `create_deep_agent` with one tool, `employee_weekly_report_orchestrator`
  (`wr_agent/tools/`). The LLM only chooses the tool's parameters; all per-employee work is deterministic Python.
  Its fixed rules are the system prompt in `wr_agent/agent/prompt.py`. Its file tools see only `workspace/`.
- **Planning**: requests with several steps ("create for X, then remind Y") are planned with `write_todos` and run as
  one tool call per step.
- **Run logs**: every run, including early exits and errors, writes `workspace/runs/<timestamp>_<mode>.md` (result,
  error log, per-employee details). The tool's returned text stays identical to the original; the log is only on
  disk. The agent reads these files to answer questions about past runs.
- **Modes** (`wr_agent/workflows/`):
  - `create`: copy the Template to `Weekly Reports/<YYYY>/<Month>/<Report Period>/` as
    `[Weekly Report: {name}] {period}`, add that title as HEADING_1, give the employee edit access, email
    `[Fill Weekly Report: {name}] {period}`.
  - `remind`: find the current report; if it is still >= 95% similar to the Template, email
    `[Reminder] [Fill Weekly Report: {name}] {period}`.
  - `share`: copy the report to the top of the Master Report (`Weekly Reports/Employees/[Weekly Report: {name}] Master Data`),
    then email the employee and their report recipients either `[Weekly Report: {name}] {period}` with
    "View Master Report" and an HTML preview, or `[Unfilled] [Weekly Report: {name}] {period}` when unfilled.
  - every mode then emails `Error Log Report - {task}` with a markdown attachment to `WR_ERROR_LOG_RECIPIENTS`.
- **Report Period**: Sunday-Saturday in Asia/Jakarta, written `15 November 2026 - 21 November 2026`. `create` uses
  next week by default (`next_period=True`); `remind` and `share` always use the current week.

## Configuration (`.env`)

Set in the environment (or a `.env` in this folder).

| Variable | Meaning |
|---|---|
| `GLCONN_BASE_URL`, `GLCONN_PAT` | GL Connectors endpoint and token |
| `WR_ADMIN_IDENTIFIER` | Admin's Google account for Drive, Docs, Gmail (e.g. `admin@example.com`) |
| `WR_SHEETS_IDENTIFIER` | Admin's Sheets integration. Sheets integrations are named after the PAT owner, not the Google email |
| `WR_TEMPLATE_DOC_ID` | Weekly Report Template doc |
| `WR_MASTER_FOLDER_ID` | "Weekly Reports" folder |
| `WR_DATA_SPREADSHEET_ID` | "WR-Agent Data": tab `Employees` (`Name`, `Email`, `Groups` comma-separated) and tab `Master Data` (`Sender Email Address`, `To Email/Alias Address` comma-separated) |
| `WR_ERROR_LOG_RECIPIENTS` | Comma-separated Error Log recipients (defaults to `WR_ADMIN_IDENTIFIER` when empty) |
| `DEEPAGENT_MODEL`, `OPENROUTER_API_KEY` | Model, e.g. `openrouter:deepseek/deepseek-v4.1-flash-1017` |

The PAT also carries other people's integrations, so every connector call passes an explicit identifier.

## Differences from the original

- Employees and groups come from the `Employees` sheet tab instead of CATAPA. Groups are listed per employee
  rather than defined by job title or level. Empty `group_names` means every employee in the sheet.
- Emails are sent from the Admin account. There is no Reply-To (GL Connectors' `send_email` does not support it),
  so a plain "Reply" goes to the Admin; "Reply All" still reaches the employee, who is always in To on share emails.
- No CC to the original's tracking mailbox.
- `sync_weekly_reports_to_shared_drive` is not included.
- Retries: only read-only connector calls are retried after a network error or timeout (up to 3 attempts).
  The original re-ran the whole per-Employee step, which could duplicate reports and emails.

## Known quirks (kept on purpose, same as the original)

1. `create` does not check for an existing report: running it twice makes two docs with the same title.
2. Re-running `share` adds the report to the Master Report again, and unfilled reports are copied too.
3. A missing report counts as **successful** in `remind` (it returns a message) but as **failed** in `share`.
4. The "filled" check reads top-level paragraphs only and ignores tables (the Accomplishments table does not count).
5. The Error Log email is sent even when nothing failed.
6. A failed email send in create/remind/share is reported in the result text, not counted as a failure.
