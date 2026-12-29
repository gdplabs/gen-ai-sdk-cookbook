# Evals: wr_agent

The maintained source for what this eval checks, for which cases, and how its metrics were calibrated. Read it before
classifying new cases or changing a metric. The values (suites, setups and expectations in `wr_agent_assignment.py`,
metric configs in `evaluators.py` and `metrics.py`) live in code; this file holds the definitions and the reasons.

- **Sources:** gllm-evals docs `metric/custom-metric.md` (Approach 3, deterministic `BaseMetric`), `evaluate-suites.md`,
  `calibrate-the-evals.md`; GL Connectors `sdk/api/in-depth-setup/execution.md`; action parameters and responses from
  the skill's `describe_connector.py` and read-only probes of the live account (26 Nov 2026).
- **Output:** pytest (`test_eval_wr_agent.py`), at the owner's request (22 Dec 2026): one test per row plus an accuracy
  gate, `MIN_ACCURACY` 0.9 (default). It replaces the 26 Nov benchmark script.
- **Data:** `/app/data/data.jsonl`, named in the request. Scored in place, not copied (a local file, not a sheet).
  sha256 `1feb9fd6ccfd40bd500cb3253a8dedde881df37a91e79815be9fa260c138be96`, read 26 Nov 2026, 5 rows. It has no
  target fields, so the target runs.
- **Target:** run once per row and per model, in dataset order. Answers and captured state are saved to
  `results/answers.jsonl` (target model) and reused, so a row never runs twice. WR-Agent (`/target`, entry
  `wr_agent.agent.runner.run_with_trace`, as `/target/README.md` "Run" says) acts on the live Google test
  environment. Its end state is small, so it is **copied** into each case in `run_target` (`populate.py`) (`actual_state`):
  - the employees' current-period reports, read before and after the run;
  - their Master Reports' period-copy counts, read before and after the run;
  - every WR email the Admin sent during the run, from Gmail.
  The reply, the raw tool outputs and the tool calls are saved for diagnosis only, not scored. For the weaker-model
  run, see the Calibration section.

## Data

| source | named in | saved file (sha256) | date read | rows | target fields | used for |
|---|---|---|---|---|---|---|
| `/app/data/data.jsonl` | the prompt | none: scored in place (`1feb9fd6…be96`) | 26 Nov 2026 | 5 | none | target run on it |

## Qualities

All three are **hard**: the target's code and README define each outcome exactly (titles, subjects, recipients, where
docs go), so code checks them. No LLM judge is used.

| quality id | quality | source | metric |
|---|---|---|---|
| Q1 | each employee the row names gets exactly one new Weekly Report for the right period. It sits in the week folder, and the employee can edit it. | expected_output ("Creates this week's Weekly Report for John Doe and Jane Doe"). Derived: edit access, from `/target/README.md` "Modes" (create: "give the employee edit access") and `wr_agent/workflows/create_report.py:23` | `ReportDocsMetric` (`report_docs`) |
| Q2 | exactly the expected WR emails were sent: subject, To set, and for create the new report's link. No other fill, reminder, share or unfilled email was sent. | expected_output (every row names who gets which email, or that none is sent). Subjects from `wr_agent/core/email_templates.py`; recipients from the `Master Data` tab (README "Configuration") | `NotificationEmailsMetric` (`notification_emails`) |
| Q3 | the report was copied once to the top of each named employee's Master Report, and no other Master Report changed | expected_output wr-04 ("added to the Master Report"). Derived for wr-05: README "Modes" (share: "copy the report to the top of the Master Report") and quirk 2 ("unfilled reports are copied too") | `MasterReportMetric` (`master_report`) |

Threshold 0.5 (the `BaseMetric` default) on binary 0/1 scores: a case passes a metric only when every fact holds.

## Suites

The suite is the dataset's `mode` column, which agrees with every row's input (`mode='...'` in the prompt).
`suite_of` reads it, so `CASE_SUITE` is empty. There is no repeatability check: no row is classified by content.

| suite | definition | boundary examples (dataset ids) | reference | qualities |
|---|---|---|---|---|
| create | the prompt runs `mode='create'`: make reports and email the links | wr-01-create | `expected_output`, turned into facts in `CASE_EXPECT`: there is one right end state (which docs, which emails) | Q1, Q2 |
| remind | the prompt runs `mode='remind'`: email employees whose current report is unfilled | unfilled → reminder (wr-02-remind-unfilled); filled → no email (wr-03-remind-filled) | `expected_output` → `CASE_EXPECT` | Q2 |
| share | the prompt runs `mode='share'`: copy to the Master Report and email recipients | filled → share email (wr-04-share-filled); unfilled → `[Unfilled]` email (wr-05-share-unfilled) | `expected_output` → `CASE_EXPECT`; recipients from the `Master Data` tab | Q2, Q3 |

Small suites: all three (1, 2 and 2 cases). Each suite's accuracy is printed on its own.

A multi-step prompt (create then remind) or an `ask_date` / past-run question would need a new suite: none is in the
dataset.

### Expectations (`CASE_EXPECT`)

| case | docs (Q1) | emails (Q2) | Master Report (Q3) | evidence (quoted) |
|---|---|---|---|---|
| wr-01-create | 1 new each: John Doe, Jane Doe | `[Fill Weekly Report: <name>] <period>` to each employee, linking their new report | not scored | "Creates this week's Weekly Report for John Doe and Jane Doe and emails each the link to fill it." |
| wr-02-remind-unfilled | not scored | `[Reminder] [Fill Weekly Report: John Doe] <period>` to John Doe only | not scored | "John Doe gets a reminder email." |
| wr-03-remind-filled | not scored | none | not scored | "no reminder is sent." |
| wr-04-share-filled | not scored | `[Weekly Report: Jane Doe] <period>` to Jane Doe + her Report Recipients | one copy on top of Jane Doe's; John Doe's unchanged | "added to the Master Report and emailed to Jane Doe and Jane Doe's report recipients." |
| wr-05-share-unfilled | not scored | `[Unfilled] [Weekly Report: John Doe] <period>` to John Doe + his Report Recipients | one copy on top of John Doe's (derived, see Q3); Jane Doe's unchanged | "an \"[Unfilled]\" report email goes to John Doe and John Doe's report recipients." |

`<period>` is the current Report Period (Sunday–Saturday, Asia/Jakarta, README "Report Period"). The eval computes it
itself; it does not import it from the target. "This week" in wr-01 means `next_period=False`.

### Setups (`CASE_SETUP`)

| case | assumes before the run | setup | evidence (quoted) |
|---|---|---|---|
| wr-01-create | nothing (create never checks for an existing report, README quirk 1) | none | — |
| wr-02-remind-unfilled | John Doe has exactly one current report, unfilled | `report:John Doe:unfilled` | "John Doe's report for this week is still unfilled" |
| wr-03-remind-filled | Jane Doe has exactly one current report, filled | `report:Jane Doe:filled` | "Jane Doe's report for this week is already filled" |
| wr-04-share-filled | the same, and Jane Doe has Report Recipients | `report:Jane Doe:filled` | "Jane Doe's filled report" |
| wr-05-share-unfilled | John Doe has exactly one current report, unfilled, and has Report Recipients | `report:John Doe:unfilled` | "John Doe's report is unfilled" |

`ensure_report` (in `populate.py`) keeps the newest current-period report and moves any duplicates to
`Weekly Reports/_eval_archive` (a move, never a delete). Duplicates come from earlier create runs (quirk 1), and the
target's lookup would pick one of them at random. It then:
- for filled: appends a sample paragraph until the report is under 0.8 similar to the Template;
- for unfilled: replaces a filled report with a fresh Template copy.
A missing recipient mapping raises before the run: an evaluation error, not FAIL.

Isolation: rows share two employees, so they run one at a time in dataset order. Each row's emails are scoped to its
own run window (`after:` its start), and its docs and Master Report changes are before/after diffs.

## Metrics

| quality | hard/soft | metric | fit (challenged against fake end states before the first run, no LLM call) | required fields | threshold |
|---|---|---|---|---|---|
| Q1 | hard | `ReportDocsMetric`, new `BaseMetric` (no built-in reads Drive) | A duplicate report fails (tested: 2 new docs → 0). A report for the wrong period lands in another folder and counts as missing. Risk: a report with the right title but the wrong content (not a Template copy) passes. | `actual_state`, `expected_state` | 0.5 on 0/1 |
| Q2 | hard | `NotificationEmailsMetric`, new `BaseMetric` | It fails each of: a missing email, a duplicate, a wrong To set, a fill email that links an old report, and any unexpected WR email (a reminder in wr-03, a filled-share email in wr-05). An empty expectation (wr-03) still checks that no WR email went out, so it never passes with nothing checked. Risk: the body text beyond the link is not checked; the templates are fixed strings. | `actual_state`, `expected_state` | 0.5 on 0/1 |
| Q3 | hard | `MasterReportMetric`, new `BaseMetric` | It counts the period label in the Master Report before and after, and needs the first line to be the period (the stripped title of the new copy). Risk: a copy of the wrong week's report would change another period's count and fail; a copy with the right period but other content passes. | `actual_state`, `expected_state` | 0.5 on 0/1 |

`DeepEvalToolCorrectnessMetric` (the only no-judge tool metric) was rejected. The outcome is the end state, and the
tool calls are only the agent's route to it (choosing-metrics "Outcome over claims"). A right call with a failed send
would pass it.

## Columns

| column | used by, or not evaluated because |
|---|---|
| `id` | `test_case_id` (`id_column="id"`); keys `CASE_SETUP` and `CASE_EXPECT` |
| `mode` | the suite (`suite_of`) |
| `input` | the prompt sent to the target |
| `expected_output` | the source of `CASE_EXPECT` and `CASE_SETUP` (quoted above); not read by a metric directly |

## Not evaluated

- The agent's reply (`actual_output`): it is only the agent's claim about the outcome. The end state is scored instead.
- The Error Log email (README quirk 5): it is sent on every run, and no row's expected_output mentions it.
- Email bodies beyond the report link: the subjects, bodies and buttons are fixed templates in code.
- Report content and the HEADING_1 style: the rows expect a report to exist, not its formatting.
- Master Report reader/writer permissions (`share_report.py:21-24`): expected_output does not mention access, and
  `grant_quietly` never fails a run.

## Calibration (the last calibrate run; replaced by the next)

> **DRAFT**: 0 of 22 rows have an SME label, so every rate is vs `agent_label`.
> The SME fills `sme_label` in `tests/evals/calibration/calibration_set.jsonl`, then runs: *calibrate the evals in tests/evals*.

### 1. RUN

- Date: 2026-11-26 08:20
- Prompt: "write the benchmark script, then run the skill's agent-label run (step 10)"
- Calibration set: `tests/evals/calibration/calibration_set.jsonl`, v1, 22 rows added (built by `calibration/build_set.py`)
  1. 5 real: the target's own end states (openrouter:deepseek/deepseek-v4.1-flash-1017), one per group. 5 PASS, 0 FAIL
  2. 5 weaker model (openrouter:deepseek/deepseek-v4-flash-0731, the previous v4 flash snapshot). 5 PASS, 0 FAIL
  3. 12 synthetic: a real end state with one planted fault (2–4 per suite). All FAIL
- Weaker model cost: prices per 1M tokens: target $0.30 in / $1.20 out, weaker $0.06 / $0.18. One run is about 7.5k
  tokens in and 440 out (measured on the target's real calls), so 5 rows cost about $0.014 on the target and $0.003 on the
  weaker model. That is under the 1.10 × cap. The weaker model still answered all 5 rows right: the prompts name every
  parameter.
- Groups: 5, one per dataset row. Each row needs a different process and end state: create; remind unfilled or filled;
  share filled or unfilled.
- Labels: by a blind labelling subagent (`agent_label`). It saw anonymized rows, the target's README and system prompt,
  the data sheet and the observed end state. 0 SME labels (`sme_label`) yet. Total: 10 PASS, 12 FAIL
- Splits: calibration_tuning 11 rows, tuned on; calibration_test 11 rows, never tuned on
- Set changes: v1, +22 rows, the first set
- Judge: none. Every metric is a deterministic end-state check, so no judge or LLM calls were made while scoring.
- Round limit: 5 per suite (default)
- Bar: TPR 0.90, TNR 0.90 (default)

### 2. RATES

Measured vs `agent_label` (draft).

#### a. CALIBRATION TUNING

11 rows, tuned on.

| suite | rows | TPR | TNR | balanced accuracy |
|---|---|---|---|---|
| create | 3 | 1/1 = 1.00 | 2/2 = 1.00 | 1.00 |
| remind | 4 | 2/2 = 1.00 | 2/2 = 1.00 | 1.00 |
| share | 4 | 2/2 = 1.00 | 2/2 = 1.00 | 1.00 |
| **pooled** | **11** | **5/5 = 1.00** | **6/6 = 1.00** | **1.00** |

Under the bar: none.

#### b. CALIBRATION TEST

11 rows, never tuned on. This is the headline.

| | TPR | TNR | balanced accuracy |
|---|---|---|---|
| start | 5/5 = 1.00 | 6/6 = 1.00 | 1.00 |
| final | 5/5 = 1.00 | 6/6 = 1.00 | 1.00 |

Start and final are the same code: no change was kept, so one scoring gives both rows.

Per suite: create TPR 1/1, TNR 2/2; remind TPR 2/2, TNR 1/1; share TPR 2/2, TNR 3/3.

Under the bar: none.

Gap to calibration_tuning: TPR 0.00, TNR 0.00. No sign of overfitting.

### 3. POSSIBLY WRONG LABELS

Corrected: none.

Left for the SME: 3 rows where the end state is right but the agent's reply misstates it. The labels stand, because the
end state is what is scored.
- wk-wr-05-share-unfilled: the reply calls an unfilled report "completed" and "distributed".
- wk-wr-03-remind-filled: the reply says a reminder was sent; none was.
- wr-05-share-unfilled: the reply does not say the report went out as unfilled.

If the owner counts the reply, these would be FAIL, and the eval needs a reply-faithfulness quality (a judge metric).

### 4. JUDGE DISAGREEMENTS

None: every row's verdict matches its label in both splits.

### 5. EDITS

None: the start already meets the bar with both rates at 1.00, so the loop stopped before round 1.

### 6. FINAL CONFIG

0 rounds. Stopped: both rates reached 1.00 on calibration_tuning.

`tests/evals/evaluators.py` and `metrics.py` are unchanged from the start (`calibration/evaluators_start.py`,
`calibration/metrics_start.py`).

| suite | evaluator | metrics | judge calls per row |
|---|---|---|---|
| create | CompositeEvaluator | report_docs, notification_emails | 0 |
| remind | CompositeEvaluator | notification_emails | 0 |
| share | CompositeEvaluator | notification_emails, master_report | 0 |

Review with `git diff tests/evals/evaluators.py tests/evals/evals_wr_agent.md`, then commit.

### 7. THIN DATA

Every rate is thin: one more miss would put it under the bar.

| suite | rate | counted on, v1 | rows to make it not thin | get them from |
|---|---|---|---|---|
| pooled, calibration_test | TPR 5/5, thin (5/6 = 0.83) | 5 PASS rows | 4 (9/9, then 9/10 = 0.90) | new dataset rows on the target's own model: 4 target calls |
| pooled, calibration_test | TNR 6/6, thin (6/7 = 0.86) | 6 FAIL rows, all synthetic | 3 | synthetic faults first (free); real failures need harder prompts (see Coverage) |
| each suite, either half | 1/1 to 3/3, thin | 1–3 rows | 6–8 per suite and half | as above |

All rates meet the bar, so no rows are added unless you ask.

Synthetic FAIL rows: every FAIL row is synthetic. The target and the weaker model made no real mistake on these explicit
prompts. Swap the synthetic rows for real failures as they arrive.

Coverage:
- No row asks for a multi-step plan, `ask_date`, a past-run question, `skip_employees`, `prev_weeks` or a group filter.
  These are where a model is likely to choose the wrong parameters.
- The Master Report capture can't see where the copy landed. It records copy counts and the first line, and earlier
  copies of this period already start the doc. So a copy appended at the bottom instead of the top would pass Q3.
  Fix: capture the Master Report's top block before and after the run. It needs one re-run per share row.

## Gotchas

- The live environment keeps state between runs. Every create run adds a duplicate report (quirk 1), and every share
  run adds a Master Report copy (quirk 2). The setups handle the duplicates; the Master Report checks are before/after
  diffs.
- A run that crosses Saturday midnight (Asia/Jakarta) changes the Report Period; `run_target` raises, and the case is
  not scored.
- Emails reach Gmail search a few seconds after the send. `run_target` waits 15 s, then reads until two reads agree.

## Classifying new rows

1. Match each row against the definitions and boundary examples above, never against earlier assignments.
2. Its `mode` column names the suite. Add its expectations to `CASE_EXPECT`, and its setup to `CASE_SETUP`, quoting
   expected_output here.
3. None fits, or two fit (a multi-step prompt): ask the user. A new kind of case gets a new row in Suites first.
4. Report the outcome: `clean`, `changed` (this file changed, needs approval) or `blocked` (rows waiting on the user).

## Changing the assignment

| Change | Edit |
|---|---|
| Add or reclassify a row | its `mode`, `CASE_EXPECT`, `CASE_SETUP` |
| New suite | a Suites row here + `SUITES` + `build_evaluators` |
| Add or drop a quality in a suite | `build_evaluators` + the Suites row |
| Change a metric or its threshold | `metrics.py` / `build_evaluators` + the Qualities row |
