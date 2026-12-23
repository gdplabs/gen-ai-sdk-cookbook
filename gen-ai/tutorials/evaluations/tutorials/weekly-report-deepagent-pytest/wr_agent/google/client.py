"""Thin wrapper around the GL Connectors SDK.

Every call names the Admin's account explicitly: the PAT is shared with other people's
integrations, so a call without an identifier could act as someone else.
"""

from __future__ import annotations

import threading
from typing import Any

from gl_connectors_sdk import GLConnectors
from gl_connectors_sdk.models.file import ConnectorFile

from wr_agent.config import Settings

# Sheets integrations are named after the PAT owner, not the Google email, so they
# need their own identifier.
SHEETS_APP = "google_sheets"

# Safe to replay after a timeout or network error: they only read. Writes are never replayed, so a lost
# response can't turn into a second Weekly Report, Master Report entry or email.
READ_ONLY_ACTIONS = frozenset(
    {
        "search_files",
        "get_file",
        "download_file",
        "get_document",
        "values_get",
        "list_emails",
        "get_email_details",
    }
)


# Every write this process made, for the Harbor task's call log (agent/runner.py): what changed in the live
# environment, independent of the text the tool or the model writes about it.
EFFECTS: list[dict[str, Any]] = []
_effects_lock = threading.Lock()
MAX_EFFECT_VALUE_CHARS = 200  # bodies and doc contents are left out; ids, recipients and subjects stay


def _effect(app: str, action: str, params: dict[str, Any]) -> dict[str, Any]:
    """A write as {app, action, params}, with long values (email bodies, doc requests) reduced to their kind."""
    kept: dict[str, Any] = {}
    for key, value in params.items():
        if key == "requests" and isinstance(value, list):
            kept[key] = [next(iter(request), "") for request in value if isinstance(request, dict)]
        elif len(str(value)) <= MAX_EFFECT_VALUE_CHARS:
            kept[key] = value
    return {"app": app, "action": action, "params": kept}


class GLActionError(RuntimeError):
    """A connector action answered with success=False."""

    def __init__(self, app: str, action: str, error: dict[str, Any]):
        """Keep the app, action and error details of the failed call."""
        self.app = app
        self.action = action
        self.code = error.get("code")
        self.error = error
        super().__init__(f"{app}.{action} failed: {error.get('message', error)}")


class GLClient:
    """Run connector actions as the Admin."""

    def __init__(self, settings: Settings, timeout: int = 60):
        """Prepare a client for the Admin's settings, with a per-call timeout in seconds."""
        self._settings = settings
        self._timeout = timeout
        # httpx clients are not shared across threads; give each worker its own.
        self._local = threading.local()

    def _connectors(self) -> GLConnectors:
        client = getattr(self._local, "client", None)
        if client is None:
            client = GLConnectors(api_base_url=self._settings.glconn_base_url)
            self._local.client = client
        return client

    def _identifier(self, app: str) -> str:
        if app == SHEETS_APP:
            return self._settings.sheets_identifier
        return self._settings.admin_identifier

    def call(self, app: str, action: str, params: dict[str, Any] | None = None) -> Any:
        """Run one action and return its data, raising GLActionError on a failed call.

        Read-only actions are replayed (up to 3 attempts) after a timeout or network error. Writes never are:
        a write whose response got lost may already have happened, and replaying it would duplicate it.
        """
        response = self._connectors().run(
            app_name=app,
            action=action,
            token=self._settings.glconn_pat,
            identifier=self._identifier(app),
            max_attempts=3,
            replay_unsafe=action in READ_ONLY_ACTIONS,
            timeout=self._timeout,
            input_=params or {},
        )
        data = response.get_data()
        if isinstance(data, dict) and data.get("success") is False:
            raise GLActionError(app, action, data.get("error") or {})
        if action not in READ_ONLY_ACTIONS:
            with _effects_lock:
                EFFECTS.append(_effect(app, action, params or {}))
        return data

    @staticmethod
    def file_text(data: ConnectorFile) -> str:
        """Decode a file returned by a download/export action."""
        return data.file.decode("utf-8", errors="replace")
