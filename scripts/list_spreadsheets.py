#!/usr/bin/env python3
"""List spreadsheets visible to the service account, newest first.

A service account only sees spreadsheets that have been explicitly shared
with its client_email address. Output is a compact table by default; pass
--json for the raw Drive API response.

Examples:
  python list_spreadsheets.py
  python list_spreadsheets.py --limit 25
  python list_spreadsheets.py --query budget         # name contains "budget"
  python list_spreadsheets.py --json                 # machine-readable
  python list_spreadsheets.py --order createdTime    # other Drive orderBy keys
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib.auth import drive_service, http_error_class  # noqa: E402
from lib.utils import die, print_json  # noqa: E402


def _format_when(iso: str) -> str:
    try:
        dt = datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone()
        return dt.strftime("%Y-%m-%d %H:%M")
    except Exception:
        return iso


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--limit", type=int, default=10, help="Max rows to return (default 10).")
    p.add_argument("--query", help="Substring filter on spreadsheet name (Drive 'name contains').")
    p.add_argument(
        "--order",
        default="modifiedTime desc",
        help="Drive orderBy expression (default 'modifiedTime desc'). e.g. 'createdTime desc', 'name'.",
    )
    p.add_argument("--json", action="store_true", help="Emit raw JSON from Drive.")
    args = p.parse_args()

    drive = drive_service()
    q_parts = [
        "mimeType='application/vnd.google-apps.spreadsheet'",
        "trashed=false",
    ]
    if args.query:
        # escape single quotes in user query
        safe = args.query.replace("'", "\\'")
        q_parts.append(f"name contains '{safe}'")

    try:
        resp = drive.files().list(
            q=" and ".join(q_parts),
            orderBy=args.order,
            pageSize=max(1, min(1000, args.limit)),
            fields="files(id,name,modifiedTime,createdTime,owners(emailAddress,displayName),webViewLink)",
        ).execute()
    except http_error_class() as e:
        die(f"Drive API error: {e}")

    files = resp.get("files", [])

    if args.json:
        print_json({"files": files})
        return 0

    if not files:
        print("(no spreadsheets visible to this service account)")
        print("Tip: share a spreadsheet with the service account's client_email,")
        print("then run this command again.")
        return 0

    # column widths
    name_w = max(4, min(50, max(len(f.get("name", "")) for f in files)))
    rows = []
    for f in files:
        rows.append(
            (
                f.get("name", "")[:name_w],
                _format_when(f.get("modifiedTime", "")),
                f.get("id", ""),
            )
        )

    header = f"{'NAME'.ljust(name_w)}  {'MODIFIED'.ljust(16)}  ID"
    print(header)
    print("-" * len(header))
    for name, modified, sid in rows:
        print(f"{name.ljust(name_w)}  {modified.ljust(16)}  {sid}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
