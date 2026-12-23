# Weekly report deep agent: pytest evals

`wr_agent/` is the agent ([AGENT.md](AGENT.md)). `tests/evals/` scores the end state it leaves in Drive, Docs and
Gmail ([tests/evals/README.md](tests/evals/README.md): cases, metrics, outcomes and side effects).

## Run

```bash
make install
cp .env.example .env                        # fill it in
uv run pytest tests/evals -k test_assignment   # no target call
uv run pytest tests/evals -rxX -v
```

> **Warning:** a row without a saved answer in `tests/evals/results/answers.jsonl` runs the agent on the live Google
> environment: it creates docs, edits Master Reports and sends real emails.

## Environment variables

Needed only for a live run. Use a test environment: the agent writes to it.

| Variable | Used for | How to get it |
|---|---|---|
| `GLCONN_BASE_URL` | GL Connectors API endpoint, for the agent and the eval | `https://connectors.glair.ai`, or your tenant's URL |
| `GLCONN_PAT` | Token for every GL Connectors call | Sign in to the GL Connectors Console. Under **Credentials**, click **Create token** (or **Manage tokens**), then **Generate token**. Copy it at once: it is shown only once |
| `WR_ADMIN_IDENTIFIER` | Account that acts on Drive, Docs and Gmail, and sends the emails | In the Console, on **Connectors**, click **Add New Integration** for Google Drive, Google Docs and Google Mail, and sign in. Use the account name shown under **Your Integrations** |
| `WR_SHEETS_IDENTIFIER` | Account that reads the data spreadsheet | The same for Google Sheets. Its name can differ from the Google email, so copy it from **Your Integrations** |
| `WR_TEMPLATE_DOC_ID` | Template copied into each new Weekly Report; also tells a filled report from an unfilled one | Create a Google Doc template. Take the ID from its URL: `docs.google.com/document/d/<ID>/edit` |
| `WR_MASTER_FOLDER_ID` | Root folder for weekly and Master Reports | Create a "Weekly Reports" Drive folder. Take the ID from its URL: `drive.google.com/drive/folders/<ID>` |
| `WR_DATA_SPREADSHEET_ID` | Employees and Report Recipients | Create a Google Sheet with the two tabs below. Take the ID from its URL: `docs.google.com/spreadsheets/d/<ID>/edit` |
| `WR_ERROR_LOG_RECIPIENTS` | Receives an Error Log email after every run | Comma-separated emails. Empty means `WR_ADMIN_IDENTIFIER` |
| `DEEPAGENT_MODEL` | The agent's model | For example `openrouter:deepseek/deepseek-v4.1-flash-1017` |
| `OPENROUTER_API_KEY` | Pays for the model calls | Create a key at <https://openrouter.ai/keys> |

The admin account needs edit access to the template, folder and spreadsheet.

Spreadsheet tabs:

| Tab | Columns |
|---|---|
| `Employees` | `Name`, `Email`, `Groups` (comma-separated) |
| `Master Data` | `Sender Email Address`, `To Email/Alias Address` (comma-separated) |

The test cases in `data/data.jsonl` expect employees named `John Doe` and `Jane Doe`, both in `Master Data`. Use inboxes
you control for every email address.
