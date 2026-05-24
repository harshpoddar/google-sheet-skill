#!/usr/bin/env python3
"""Generic spreadsheets.batchUpdate escape hatch.

The Sheets v4 batchUpdate endpoint accepts many request kinds:
  - addSheet / deleteSheet / duplicateSheet / updateSheetProperties
  - updateCells / repeatCell / mergeCells / unmergeCells
  - autoResizeDimensions / updateDimensionProperties / insertDimension / deleteDimension
  - addNamedRange / deleteNamedRange / updateNamedRange
  - addProtectedRange / addBanding / addFilterView / addChart
  - sortRange / setBasicFilter / clearBasicFilter
  - addDataValidation / setDataValidation
  - findReplace / autoFill / textToColumns
  - addTable / updateTable / deleteTable           (see also add_table.py)
  - addConditionalFormatRule / updateConditionalFormatRule / deleteConditionalFormatRule  (see also conditional_format.py)
  - updateBanding / updateChartSpec / etc.
  - pivot tables via updateCells {pivotTable: {...}} (see also create_pivot.py)

This script passes a raw 'requests' array straight through. Use it when no
dedicated script covers the operation you need.

Examples:
  # add a new sheet (tab)
  python batch_update.py <ID> --requests '[{"addSheet":{"properties":{"title":"Q2"}}}]'

  # delete a sheet
  python batch_update.py <ID> --requests '[{"deleteSheet":{"sheetId":123456789}}]'

  # merge cells A1:C1 on sheetId 0
  python batch_update.py <ID> --requests '[
    {"mergeCells":{"range":{"sheetId":0,"startRowIndex":0,"endRowIndex":1,"startColumnIndex":0,"endColumnIndex":3},"mergeType":"MERGE_ALL"}}
  ]'

  # large batch from file
  python batch_update.py <ID> --requests-file ops.json

  # find/replace
  python batch_update.py <ID> --requests '[
    {"findReplace":{"find":"foo","replacement":"bar","allSheets":true}}
  ]'
"""
from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib.auth import sheets_service, http_error_class  # noqa: E402
from lib.utils import die, load_json_arg, print_json  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("spreadsheet_id")
    p.add_argument("--requests", help="Inline JSON array of request objects.")
    p.add_argument("--requests-file", help="Path to JSON file containing the requests array.")
    p.add_argument(
        "--include-spreadsheet-in-response",
        action="store_true",
        help="Echo the post-update spreadsheet metadata back.",
    )
    p.add_argument(
        "--response-include-grid-data",
        action="store_true",
        help="When echoing the spreadsheet, include grid data (heavy).",
    )
    p.add_argument(
        "--response-ranges",
        nargs="*",
        default=None,
        help="A1 ranges to limit the echoed spreadsheet to.",
    )
    p.add_argument("--json", action="store_true")
    args = p.parse_args()

    requests = load_json_arg(args.requests, args.requests_file, "requests")
    if not isinstance(requests, list):
        die("ERROR: --requests must decode to a JSON array.")

    body = {
        "requests": requests,
        "includeSpreadsheetInResponse": args.include_spreadsheet_in_response,
        "responseIncludeGridData": args.response_include_grid_data,
    }
    if args.response_ranges:
        body["responseRanges"] = args.response_ranges

    svc = sheets_service()
    try:
        result = svc.spreadsheets().batchUpdate(spreadsheetId=args.spreadsheet_id, body=body).execute()
    except http_error_class() as e:
        die(f"Sheets API error: {e}")

    if args.json:
        print_json(result)
        return 0

    replies = result.get("replies", [])
    print(f"OK: {len(replies)} request(s) applied.")
    # Show any reply with useful payload
    for i, r in enumerate(replies):
        if r:
            print(f"  reply[{i}]: {list(r.keys())}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
