#!/usr/bin/env python3
"""Read cell values from one or more ranges.

Single range  ->  spreadsheets.values.get
Multi range   ->  spreadsheets.values.batchGet

Examples:
  python read_values.py <ID> 'Sheet1!A1:C10'
  python read_values.py <ID> 'Sheet1!A1:C10' --render UNFORMATTED_VALUE
  python read_values.py <ID> 'Sheet1!A1:A' --major-dimension COLUMNS
  python read_values.py <ID> 'Sheet1!A:A' 'Sheet1!C:C' --csv          # multi-range
  python read_values.py <ID> 'Sheet1!A1:C10' --json
"""
from __future__ import annotations

import argparse
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib.auth import sheets_service, http_error_class  # noqa: E402
from lib.utils import die, print_json  # noqa: E402

RENDER_CHOICES = ["FORMATTED_VALUE", "UNFORMATTED_VALUE", "FORMULA"]
DATE_TIME_CHOICES = ["SERIAL_NUMBER", "FORMATTED_STRING"]
DIM_CHOICES = ["ROWS", "COLUMNS"]


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("spreadsheet_id")
    p.add_argument("ranges", nargs="+", help="One or more A1 ranges, e.g. 'Sheet1!A1:C10'.")
    p.add_argument("--render", choices=RENDER_CHOICES, default="FORMATTED_VALUE")
    p.add_argument("--date-time-render", choices=DATE_TIME_CHOICES, default="FORMATTED_STRING")
    p.add_argument("--major-dimension", choices=DIM_CHOICES, default="ROWS")
    out = p.add_mutually_exclusive_group()
    out.add_argument("--json", action="store_true", help="Raw API JSON.")
    out.add_argument("--csv", action="store_true", help="CSV (single range) or concatenated CSV w/ headers.")
    args = p.parse_args()

    svc = sheets_service()
    try:
        if len(args.ranges) == 1:
            resp = svc.spreadsheets().values().get(
                spreadsheetId=args.spreadsheet_id,
                range=args.ranges[0],
                valueRenderOption=args.render,
                dateTimeRenderOption=args.date_time_render,
                majorDimension=args.major_dimension,
            ).execute()
            ranges_payload = [resp]
        else:
            resp = svc.spreadsheets().values().batchGet(
                spreadsheetId=args.spreadsheet_id,
                ranges=args.ranges,
                valueRenderOption=args.render,
                dateTimeRenderOption=args.date_time_render,
                majorDimension=args.major_dimension,
            ).execute()
            ranges_payload = resp.get("valueRanges", [])
    except http_error_class() as e:
        die(f"Sheets API error: {e}")

    if args.json:
        print_json(resp)
        return 0

    if args.csv:
        w = csv.writer(sys.stdout)
        for i, vr in enumerate(ranges_payload):
            if len(ranges_payload) > 1:
                w.writerow([f"# {vr.get('range', '')}"])
            for row in vr.get("values", []):
                w.writerow(row)
            if len(ranges_payload) > 1 and i != len(ranges_payload) - 1:
                w.writerow([])
        return 0

    # default: aligned table
    for vr in ranges_payload:
        print(f"# {vr.get('range', '')}")
        rows = vr.get("values", [])
        if not rows:
            print("  (empty)")
            continue
        widths = [0] * max(len(r) for r in rows)
        for r in rows:
            for i, cell in enumerate(r):
                widths[i] = max(widths[i], len(str(cell)))
        for r in rows:
            padded = [str(c).ljust(widths[i]) for i, c in enumerate(r)]
            # right-pad missing trailing cells
            while len(padded) < len(widths):
                padded.append(" " * widths[len(padded)])
            print("  " + "  ".join(padded))
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
