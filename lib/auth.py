"""Shared Google API auth helpers for the google-sheets skill.

Two auth modes are supported. The skill picks the first one configured:

  1. SERVICE ACCOUNT  (recommended for automation, headless servers)
     env: GOOGLE_APPLICATION_CREDENTIALS = path to service account JSON key
     scope: only sheets explicitly SHARED with the service account email

  2. OAUTH USER       (recommended for accessing your own personal sheets)
     env: GOOGLE_OAUTH_CLIENT_SECRETS = path to OAuth client_secret JSON
          GOOGLE_OAUTH_TOKEN_PATH     = (optional) where to cache the token,
                                        default ~/.config/google-sheet-skill/token.json
     bootstrap: run scripts/auth_login.py once to grant consent in browser
     scope: every spreadsheet the signed-in user can see

If neither env var is set the script prints setup instructions and exits.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

ENV_SA = "GOOGLE_APPLICATION_CREDENTIALS"
ENV_OAUTH_SECRETS = "GOOGLE_OAUTH_CLIENT_SECRETS"
ENV_OAUTH_TOKEN = "GOOGLE_OAUTH_TOKEN_PATH"

DEFAULT_TOKEN_PATH = Path.home() / ".config" / "google-sheet-skill" / "token.json"

SETUP_INSTRUCTIONS = f"""\
ERROR: Google credentials are not configured. Pick ONE of the two modes:

────────────────────────────────────────────────────────────────────
Option A — Service account (headless, automation, CI)
────────────────────────────────────────────────────────────────────
  1. Create/select a project at https://console.cloud.google.com/
  2. Enable APIs: Google Sheets API and Google Drive API
  3. Create a service account and download a JSON key
  4. SHARE each spreadsheet you want to access with the account's
     client_email (the address inside the JSON file). Without sharing,
     the account cannot see your sheets.
  5. Export the path:

       export {ENV_SA}="/absolute/path/to/service-account.json"

────────────────────────────────────────────────────────────────────
Option B — OAuth user (access YOUR own sheets without sharing each)
────────────────────────────────────────────────────────────────────
  1. Create/select a project at https://console.cloud.google.com/
  2. Enable APIs: Google Sheets API and Google Drive API
  3. Configure the OAuth consent screen (External / Testing is fine)
  4. Create OAuth client ID, type "Desktop app", download client_secret.json
  5. Export the path and run the one-time login:

       export {ENV_OAUTH_SECRETS}="/absolute/path/to/client_secret.json"
       python scripts/auth_login.py

     This opens a browser, asks for consent, and caches a refresh token
     at {DEFAULT_TOKEN_PATH}
     (override location with {ENV_OAUTH_TOKEN}).

Then re-run your command.
"""


def _fail(msg: str) -> "None":
    sys.stderr.write(msg.rstrip() + "\n")
    sys.exit(1)


def _load_libs(oauth: bool = False):
    try:
        from google.oauth2 import service_account  # type: ignore
        from google.oauth2.credentials import Credentials as UserCreds  # type: ignore
        from google.auth.transport.requests import Request  # type: ignore
        from googleapiclient.discovery import build  # type: ignore
        from googleapiclient.errors import HttpError  # type: ignore
        bundle = {
            "service_account": service_account,
            "UserCreds": UserCreds,
            "Request": Request,
            "build": build,
            "HttpError": HttpError,
        }
        if oauth:
            from google_auth_oauthlib.flow import InstalledAppFlow  # type: ignore
            bundle["InstalledAppFlow"] = InstalledAppFlow
        return bundle
    except ImportError as e:
        req = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "requirements.txt"
        )
        _fail(
            "ERROR: Required Python package missing: "
            + str(e)
            + f"\nInstall with:\n  pip install -r {req}"
        )


def _token_path() -> Path:
    custom = os.environ.get(ENV_OAUTH_TOKEN)
    return Path(custom) if custom else DEFAULT_TOKEN_PATH


def _load_oauth_creds(interactive: bool = False):
    libs = _load_libs(oauth=interactive)
    UserCreds = libs["UserCreds"]
    Request = libs["Request"]

    token_path = _token_path()
    creds = None
    if token_path.is_file():
        creds = UserCreds.from_authorized_user_file(str(token_path), SCOPES)

    if creds and creds.valid:
        return creds

    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            _save_oauth_creds(creds)
            return creds
        except Exception as e:  # noqa: BLE001
            sys.stderr.write(f"warning: token refresh failed ({e}); re-authenticating...\n")

    if not interactive:
        secrets = os.environ.get(ENV_OAUTH_SECRETS)
        _fail(
            "ERROR: OAuth token is missing or expired and cannot be refreshed.\n"
            f"Run the one-time login: python scripts/auth_login.py\n"
            f"(uses {ENV_OAUTH_SECRETS}={secrets or '<unset>'})"
        )

    # interactive: run the consent flow
    secrets = os.environ.get(ENV_OAUTH_SECRETS)
    if not secrets or not os.path.isfile(secrets):
        _fail(SETUP_INSTRUCTIONS)
    InstalledAppFlow = libs["InstalledAppFlow"]
    flow = InstalledAppFlow.from_client_secrets_file(secrets, SCOPES)
    creds = flow.run_local_server(port=0, open_browser=True)
    _save_oauth_creds(creds)
    return creds


def _save_oauth_creds(creds) -> "None":
    p = _token_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(creds.to_json())
    try:
        os.chmod(p, 0o600)
    except OSError:
        pass


def _auth_mode() -> str:
    if os.environ.get(ENV_SA):
        return "service_account"
    if os.environ.get(ENV_OAUTH_SECRETS) or _token_path().is_file():
        return "oauth"
    return "none"


def load_credentials():
    mode = _auth_mode()
    if mode == "service_account":
        path = os.environ[ENV_SA]
        if not os.path.isfile(path):
            _fail(f"ERROR: {ENV_SA}='{path}' but no file exists there.\n\n" + SETUP_INSTRUCTIONS)
        libs = _load_libs()
        return libs["service_account"].Credentials.from_service_account_file(path, scopes=SCOPES)
    if mode == "oauth":
        return _load_oauth_creds(interactive=False)
    _fail(SETUP_INSTRUCTIONS)


def interactive_oauth_login():
    """Run the OAuth consent flow and cache the token. Used by auth_login.py."""
    return _load_oauth_creds(interactive=True)


def sheets_service():
    creds = load_credentials()
    return _load_libs()["build"]("sheets", "v4", credentials=creds, cache_discovery=False)


def drive_service():
    creds = load_credentials()
    return _load_libs()["build"]("drive", "v3", credentials=creds, cache_discovery=False)


def http_error_class():
    return _load_libs()["HttpError"]


def describe_auth() -> str:
    mode = _auth_mode()
    if mode == "service_account":
        return f"service account ({os.environ[ENV_SA]})"
    if mode == "oauth":
        return f"oauth user (token at {_token_path()})"
    return "not configured"
