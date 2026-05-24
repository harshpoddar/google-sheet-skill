#!/usr/bin/env python3
"""Fetch spreadsheet metadata: title, sheet (tab) IDs, sheet sizes, named ranges.

Most batch-update operations require the numeric sheetId of a tab (NOT its
title). Call this script first to discover those IDs.

Examples:
  python get_metadata.py <SPREADSHEET_ID>
  python get_metadata.py <SPREADSHEET_ID> --json
  python get_metadata.py <SPREADSHEET_ID> --include-grid-data    # heavy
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
    p.add_argument("spreadsheet_id")
    p.add_argument("--json", action="store_true", help="Emit raw API JSON.")
    p.add_argument(
        "--include-grid-data",
        action="store_true",
        help="Include full grid data (cell values, formatting). Heavy; rarely needed.",
    )
    p.add_argument(
        "--fields",
        default=None,
        help="Custom fields mask. Defaults to a compact mask with sheet IDs and properties.",
    )
    args = p.parse_args()

    svc = sheets_service()
    fields = args.fields or (
        "spreadsheetId,spreadsheetUrl,properties(title,locale,timeZone),"
        "sheets(properties(sheetId,title,index,sheetType,gridProperties)),"
        "namedRanges(namedRangeId,name,range)"
    )
    try:
        result = svc.spreadsheets().get(
            spreadsheetId=args.spreadsheet_id,
            includeGridData=args.include_grid_data,
            fields=fields if not args.include_grid_data else None,
        ).execute()
    except http_error_class() as e:
        die(f"Sheets API error: {e}")

    if args.json:
        print_json(result)
        return 0

    title = result.get("properties", {}).get("title", "(untitled)")
    print(f"Title:      {title}")
    print(f"ID:         {result.get('spreadsheetId')}")
    print(f"URL:        {result.get('spreadsheetUrl', '')}")
    print()
    print("Sheets (tabs):")
    print(f"  {'INDEX':<5}  {'SHEET_ID':<12}  {'ROWS':>6}  {'COLS':>6}  TITLE")
    for s in result.get("sheets", []):
        props = s.get("properties", {})
        grid = props.get("gridProperties", {})
        print(
            f"  {props.get('index', ''):<5}  {props.get('sheetId', ''):<12}  "
            f"{grid.get('rowCount', ''):>6}  {grid.get('columnCount', ''):>6}  {props.get('title', '')}"
        )

    nrs = result.get("namedRanges") or []
    if nrs:
        print()
        print("Named ranges:")
        for nr in nrs:
            r = nr.get("range", {})
            print(
                f"  {nr.get('name')}  (sheetId={r.get('sheetId')} "
                f"rows {r.get('startRowIndex','-')}..{r.get('endRowIndex','-')}, "
                f"cols {r.get('startColumnIndex','-')}..{r.get('endColumnIndex','-')})"
            )

    return 0


if __name__ == "__main__":
    sys.exit(main())
