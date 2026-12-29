"""Settings read from the environment (.env)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
WORKSPACE_DIR = PROJECT_ROOT / "workspace"
RUNS_DIR = WORKSPACE_DIR / "runs"

# Fixed behaviour copied from the original WR-Agent.
TIMEZONE = "Asia/Jakarta"
REPORT_LABEL = "Weekly Report"
SIMILARITY_THRESHOLD = 0.95
EMPLOYEES_TAB = "Employees"
NAME_COLUMN = "Name"
EMAIL_COLUMN = "Email"
GROUPS_COLUMN = "Groups"  # comma-separated
# The Report Recipient mapping, keyed by the Employee's email. The tab name and the first header come from the
# original; the recipients header is shortened (the original's carried a long note after a line break).
RECIPIENTS_TAB = "Master Data"
EMPLOYEE_EMAIL_COLUMN = "Sender Email Address"
RECIPIENT_COLUMN = "To Email/Alias Address"  # comma-separated


class ConfigError(RuntimeError):
    """A required setting is missing."""


@dataclass(frozen=True)
class Settings:
    """Everything the agent needs to reach the Admin's Google resources."""

    glconn_base_url: str
    glconn_pat: str
    admin_identifier: str
    sheets_identifier: str
    template_doc_id: str
    master_folder_id: str
    data_spreadsheet_id: str
    error_log_recipients: tuple[str, ...]
    model: str

    @classmethod
    def from_env(cls) -> Settings:
        """Read the settings from the environment (and `.env`).

        Raises:
            ConfigError: When a required variable is missing or empty.
        """
        load_dotenv(PROJECT_ROOT / ".env")
        required = {
            "glconn_base_url": "GLCONN_BASE_URL",
            "glconn_pat": "GLCONN_PAT",
            "admin_identifier": "WR_ADMIN_IDENTIFIER",
            "sheets_identifier": "WR_SHEETS_IDENTIFIER",
            "template_doc_id": "WR_TEMPLATE_DOC_ID",
            "master_folder_id": "WR_MASTER_FOLDER_ID",
            "data_spreadsheet_id": "WR_DATA_SPREADSHEET_ID",
            "model": "DEEPAGENT_MODEL",
        }
        values = {field: os.getenv(var, "").strip() for field, var in required.items()}
        missing = [required[field] for field, value in values.items() if not value]
        if missing:
            raise ConfigError(f"Missing environment variables: {', '.join(missing)}")
        recipients = tuple(
            email.strip() for email in os.getenv("WR_ERROR_LOG_RECIPIENTS", "").split(",") if email.strip()
        )
        # The Error Log goes to the Admin unless .env names other recipients.
        return cls(**values, error_log_recipients=recipients or (values["admin_identifier"],))
