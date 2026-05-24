#!/usr/bin/env python3
"""Write values to a range. Single-range or batch.

Single range  ->  spreadsheets.values.update
Multi range   ->  spreadsheets.values.batchUpdate

valueInputOption:
  RAW          - values stored exactly as given (no parsing of formulas/dates)
  USER_ENTERED - values parsed as if a user typed them (formulas, dates, etc.)

Examples:
  # one range, inline values
  python write_values.py <ID> 'Sheet1!A1:B2' --values '[["a","b"],["c","d"]]'

  # one range, values from CSV file
  python write_values.py <ID> 'Sheet1!A1' --csv-file data.csv

  # one range, values from JSON file (a list of rows)
  python write_values.py <ID> 'Sheet1!A1' --values-file rows.json

  # multi-range batch
  python write_values.py <ID> --batch-file batch.json
    # batch.json: [{"range":"S1!A1","values":[["x"]]}, {"range":"S1!B1","values":[["y"]]}]

  # write formulas (must use USER_ENTERED)
  python write_values.py <ID> 'Sheet1!C1' --values '[["=SUM(A1:B1)"]]' --input-option USER_ENTERED
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib.auth import sheets_service, http_error_class  # noqa: E402
from lib.utils import die, load_json_arg, print_json  # noqa: E402

INPUT_OPTIONS = ["RAW", "USER_ENTERED"]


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
    p.add_argument("range", nargs="?", help="A1 range (required for single-range mode).")
    src = p.add_argument_group("values source (single-range)")
    src.add_argument("--values", help="Inline JSON array of rows, e.g. '[[\"a\",\"b\"],[\"c\",\"d\"]]'.")
    src.add_argument("--values-file", help="Path to JSON file containing a list of rows.")
    src.add_argument("--csv-file", help="Path to a CSV file.")
    p.add_argument(
        "--batch-file",
        help="Path to a JSON file with a list of {range, values, majorDimension?} objects "
        "for batchUpdate. When set, the positional 'range' and value sources are ignored.",
    )
    p.add_argument("--input-option", choices=INPUT_OPTIONS, default="USER_ENTERED")
    p.add_argument("--major-dimension", choices=["ROWS", "COLUMNS"], default="ROWS")
    p.add_argument("--include-values-in-response", action="store_true")
    p.add_argument("--json", action="store_true")
    args = p.parse_args()

    svc = sheets_service()

    try:
        if args.batch_file:
            with open(args.batch_file) as f:
                data = json.load(f)
            body = {
                "valueInputOption": args.input_option,
                "data": data,
                "includeValuesInResponse": args.include_values_in_response,
            }
            result = svc.spreadsheets().values().batchUpdate(
                spreadsheetId=args.spreadsheet_id, body=body
            ).execute()
        else:
            if not args.range:
                die("ERROR: positional 'range' is required unless --batch-file is given.")
            values = load_values(args)
            body = {"values": values, "majorDimension": args.major_dimension}
            result = svc.spreadsheets().values().update(
                spreadsheetId=args.spreadsheet_id,
                range=args.range,
                valueInputOption=args.input_option,
                includeValuesInResponse=args.include_values_in_response,
                body=body,
            ).execute()
    except http_error_class() as e:
        die(f"Sheets API error: {e}")
    except (OSError, json.JSONDecodeError) as e:
        die(f"ERROR loading values: {e}")

    if args.json:
        print_json(result)
        return 0

    if args.batch_file:
        print(
            f"Batch update: {result.get('totalUpdatedRanges', '?')} ranges, "
            f"{result.get('totalUpdatedCells', '?')} cells, "
            f"{result.get('totalUpdatedRows', '?')} rows, "
            f"{result.get('totalUpdatedColumns', '?')} cols"
        )
    else:
        print(
            f"Updated {result.get('updatedRange')}: "
            f"{result.get('updatedCells', 0)} cells, "
            f"{result.get('updatedRows', 0)} rows, "
            f"{result.get('updatedColumns', 0)} cols"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
