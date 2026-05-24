#!/usr/bin/env python3
"""One-time OAuth login: opens a browser, asks for consent, caches a refresh token.

Run this ONCE before invoking any other script in OAuth mode. Requires
GOOGLE_OAUTH_CLIENT_SECRETS to point at a Desktop-app OAuth client_secret JSON.

Examples:
  export GOOGLE_OAUTH_CLIENT_SECRETS="/abs/path/client_secret.json"
  python scripts/auth_login.py

Optional:
  export GOOGLE_OAUTH_TOKEN_PATH="/custom/path/token.json"   # default ~/.config/google-sheet-skill/token.json
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib.auth import interactive_oauth_login, describe_auth, ENV_OAUTH_SECRETS  # noqa: E402


def main() -> int:
    if not os.environ.get(ENV_OAUTH_SECRETS):
        sys.stderr.write(
            f"ERROR: {ENV_OAUTH_SECRETS} is not set.\n"
            "Download a Desktop-app OAuth client from Google Cloud Console\n"
            "(APIs & Services > Credentials > Create Credentials > OAuth client ID),\n"
            "then:\n"
            f'  export {ENV_OAUTH_SECRETS}="/abs/path/to/client_secret.json"\n'
        )
        return 1
    print("Opening browser for Google consent... approve access, then return here.")
    interactive_oauth_login()
    print()
    print("OAuth login successful.")
    print(f"Active credentials: {describe_auth()}")
    print("You can now run the other scripts.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
