#!/usr/bin/env python3
"""Create a new spreadsheet, optionally with multiple sheets/tabs.

Examples:
  python create_spreadsheet.py "Q1 Budget"
  python create_spreadsheet.py "Q1 Budget" --sheets Summary Detail Charts
  python create_spreadsheet.py "Big" --sheets Data --rows 5000 --cols 30
  python create_spreadsheet.py "Foo" --locale en_US --timezone America/Los_Angeles
"""
from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib.auth import sheets_service, http_error_class  # noqa: E402
from lib.utils import die, print_json  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("title", help="Spreadsheet title.")
    p.add_argument("--sheets", nargs="*", default=["Sheet1"], help="Sheet (tab) names. Default: Sheet1.")
    p.add_argument("--rows", type=int, default=1000, help="Row count per sheet (default 1000).")
    p.add_argument("--cols", type=int, default=26, help="Column count per sheet (default 26).")
    p.add_argument("--locale", default=None, help="e.g. en_US, fr_FR. Default: account default.")
    p.add_argument("--timezone", default=None, help="e.g. America/Los_Angeles. Default: account default.")
    p.add_argument("--json", action="store_true", help="Emit raw API response.")
    args = p.parse_args()

    props = {"title": args.title}
    if args.locale:
        props["locale"] = args.locale
    if args.timezone:
        props["timeZone"] = args.timezone

    sheets = []
    for i, name in enumerate(args.sheets):
        sheets.append(
            {
                "properties": {
                    "title": name,
                    "index": i,
                    "gridProperties": {"rowCount": args.rows, "columnCount": args.cols},
                }
            }
        )

    body = {"properties": props, "sheets": sheets}

    svc = sheets_service()
    try:
        result = svc.spreadsheets().create(
            body=body,
            fields="spreadsheetId,spreadsheetUrl,properties(title),sheets(properties(sheetId,title))",
        ).execute()
    except http_error_class() as e:
        die(f"Sheets API error: {e}")

    if args.json:
        print_json(result)
        return 0

    print(f"Created: {result['properties']['title']}")
    print(f"  ID:  {result['spreadsheetId']}")
    print(f"  URL: {result['spreadsheetUrl']}")
    print("  Sheets:")
    for s in result.get("sheets", []):
        sp = s["properties"]
        print(f"    - {sp['title']}  (sheetId={sp['sheetId']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
