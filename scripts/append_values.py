#!/usr/bin/env python3
"""Append rows after the last filled row of a table.

spreadsheets.values.append walks the given range, finds the bottom of the
table, then writes the new values below it.

insertDataOption:
  INSERT_ROWS  - shift existing data down to make space (default; safest)
  OVERWRITE    - overwrite existing rows starting at the first empty row

If the user gives a SPREADSHEET NAME (not an ID), resolve it first with:
  python list_spreadsheets.py --query "<name>"

Examples:
  # append one row to Sheet1
  python append_values.py <ID> 'Sheet1!A:A' --values '[["2026-05-23","hello","world"]]'

  # append from CSV (header rows: include or omit; up to you)
  python append_values.py <ID> 'Sheet1!A:A' --csv-file new_rows.csv

  # OVERWRITE mode (don't insert blank rows)
  python append_values.py <ID> 'Sheet1!A:A' --values '[["x"]]' --insert-option OVERWRITE
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib.auth import sheets_service, http_error_class  # noqa: E402
from lib.utils import die, print_json  # noqa: E402

INPUT_OPTIONS = ["RAW", "USER_ENTERED"]
INSERT_OPTIONS = ["INSERT_ROWS", "OVERWRITE"]


def load_values(args) -> list[list]:
    sources = sum(1 for x in (args.values, args.values_file, args.csv_file) if x)
    if sources != 1:
        die("ERROR: pass exactly one of --values, --values-file, or --csv-file.")
    if args.values:
        return json.loads(args.values)
    if args.values_file:
        with open(args.values_file) as f:
            return json.load(f)
    rows: list[list] = []
    with open(args.csv_file, newline="") as f:
        for row in csv.reader(f):
            rows.append(row)
    return rows


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("spreadsheet_id")
    p.add_argument("range", help="A1 range to search for the table, e.g. 'Sheet1!A:A' or 'Sheet1!A1'.")
    p.add_argument("--values", help="Inline JSON array of rows.")
    p.add_argument("--values-file", help="Path to JSON file containing a list of rows.")
    p.add_argument("--csv-file", help="Path to CSV file.")
    p.add_argument("--input-option", choices=INPUT_OPTIONS, default="USER_ENTERED")
    p.add_argument("--insert-option", choices=INSERT_OPTIONS, default="INSERT_ROWS")
    p.add_argument("--include-values-in-response", action="store_true")
    p.add_argument("--json", action="store_true")
    args = p.parse_args()

    try:
        values = load_values(args)
    except (OSError, json.JSONDecodeError) as e:
        die(f"ERROR loading values: {e}")

    svc = sheets_service()
    try:
        result = svc.spreadsheets().values().append(
            spreadsheetId=args.spreadsheet_id,
            range=args.range,
            valueInputOption=args.input_option,
            insertDataOption=args.insert_option,
            includeValuesInResponse=args.include_values_in_response,
            body={"values": values},
        ).execute()
    except http_error_class() as e:
        die(f"Sheets API error: {e}")

    if args.json:
        print_json(result)
        return 0

    upd = result.get("updates", {})
    print(
        f"Appended to {upd.get('updatedRange','?')}: "
        f"{upd.get('updatedRows',0)} rows, "
        f"{upd.get('updatedCells',0)} cells "
        f"(table range expanded to {result.get('tableRange','?')})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
