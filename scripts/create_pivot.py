#!/usr/bin/env python3
"""Create a pivot table at a destination cell.

A pivot table is stored as a single cell with userEnteredValue.pivotTable.
This script sends an updateCells request with that value.

You pass:
  * source range (sheetId + rows/cols, half-open)
  * destination anchor (sheetId + row + col)
  * rows: list of PivotGroup specs   (rows in the pivot)
  * columns: list of PivotGroup specs (columns in the pivot)
  * values: list of PivotValue specs  (aggregations)
  * filters: optional list of filter specs

PivotGroup (each item is a JSON object):
  {
    "sourceColumnOffset": 0,            # 0-based column index within source
    "showTotals": true,
    "sortOrder": "ASCENDING",           # or DESCENDING
    "label": "Region",                  # optional override
    "valueBucket": {                    # optional, sort groups by a value
      "valuesIndex": 0,                 # which PivotValue to sort by
      "buckets": [{"stringValue": "x"}] # rarely needed
    },
    "repeatHeadings": false,
    "groupRule": {                      # optional bucketing
      "histogramRule": {"interval": 10, "start": 0, "end": 100}
      # OR "dateTimeRule": {"type": "MONTH"}    types: SECOND/MINUTE/HOUR/HOUR_MINUTE/HOUR_MINUTE_AMPM/DAY_OF_WEEK/DAY_OF_YEAR/DAY_OF_MONTH/DAY_MONTH/MONTH/QUARTER/YEAR/YEAR_MONTH/YEAR_QUARTER/YEAR_MONTH_DAY
      # OR "manualRule": {"groups": [{"groupName":"Q1","items":[{"stringValue":"Jan"}, ...]}]}
    }
  }

PivotValue:
  {
    "summarizeFunction": "SUM",   # SUM, COUNTA, COUNT, COUNTUNIQUE, AVERAGE, MAX, MIN, MEDIAN, PRODUCT, STDEV, STDEVP, VAR, VARP, CUSTOM
    "sourceColumnOffset": 3,
    "name": "Total Revenue",      # optional column header
    "formula": "=Revenue/Units",  # only with summarizeFunction CUSTOM
    "calculatedDisplayType": "PERCENT_OF_GRAND_TOTAL"  # PERCENT_OF_*: ROW_TOTAL, COLUMN_TOTAL, GRAND_TOTAL
  }

PivotFilter (under valueLayout horizontal or in filterSpecs):
  {
    "columnOffsetIndex": 2,
    "filterCriteria": {
      "visibleValues": ["West", "East"],
      "condition": {"type": "NUMBER_GREATER", "values": [{"userEnteredValue":"100"}]},
      "visibleByDefault": true
    }
  }

Examples:
  # Sum of column D, broken down by rows = column A, columns = column B
  python create_pivot.py <ID> \\
      --source-sheet-id 0 --source-end-row 100 --source-end-col 5 \\
      --dest-sheet-id 1 --dest-row 0 --dest-col 0 \\
      --rows '[{"sourceColumnOffset":0,"sortOrder":"ASCENDING","showTotals":true}]' \\
      --columns '[{"sourceColumnOffset":1,"sortOrder":"ASCENDING","showTotals":true}]' \\
      --values '[{"summarizeFunction":"SUM","sourceColumnOffset":3,"name":"Total"}]'

  # Group dates by month, count rows
  python create_pivot.py <ID> \\
      --source-sheet-id 0 --source-end-row 5000 --source-end-col 4 \\
      --dest-sheet-id 1 --dest-row 0 --dest-col 0 \\
      --rows '[{"sourceColumnOffset":0,"groupRule":{"dateTimeRule":{"type":"YEAR_MONTH"}}}]' \\
      --values '[{"summarizeFunction":"COUNTA","sourceColumnOffset":1,"name":"Rows"}]'

  # Use a JSON file for the whole pivot spec
  python create_pivot.py <ID> --pivot-file spec.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib.auth import sheets_service, http_error_class  # noqa: E402
from lib.utils import die, print_json  # noqa: E402

VALUE_LAYOUTS = ["HORIZONTAL", "VERTICAL"]


def parse_json_arg(label: str, val: str | None) -> list:
    if not val:
        return []
    try:
        out = json.loads(val)
    except json.JSONDecodeError as e:
        die(f"ERROR: --{label} is not valid JSON: {e}")
    if not isinstance(out, list):
        die(f"ERROR: --{label} must be a JSON array.")
    return out


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("spreadsheet_id")

    src = p.add_argument_group("source range")
    src.add_argument("--source-sheet-id", type=int)
    src.add_argument("--source-start-row", type=int, default=0)
    src.add_argument("--source-end-row", type=int)
    src.add_argument("--source-start-col", type=int, default=0)
    src.add_argument("--source-end-col", type=int)
    src.add_argument(
        "--data-source-id",
        default=None,
        help="If pivot is on a connected data source instead of grid data.",
    )

    dst = p.add_argument_group("destination anchor")
    dst.add_argument("--dest-sheet-id", type=int)
    dst.add_argument("--dest-row", type=int, default=0)
    dst.add_argument("--dest-col", type=int, default=0)

    pv = p.add_argument_group("pivot definition")
    pv.add_argument("--rows", help="JSON array of PivotGroup specs.")
    pv.add_argument("--columns", help="JSON array of PivotGroup specs.")
    pv.add_argument("--values", help="JSON array of PivotValue specs.")
    pv.add_argument("--filter-specs", help="JSON array of PivotFilterSpec objects.")
    pv.add_argument("--value-layout", choices=VALUE_LAYOUTS, default="HORIZONTAL")

    pv.add_argument(
        "--pivot-file",
        help="Path to a full pivot spec JSON (overrides --rows/--columns/--values/etc.). "
        "May also include 'source', 'dataSourceId', and 'valueLayout'.",
    )
    p.add_argument("--json", action="store_true")
    args = p.parse_args()

    if args.pivot_file:
        with open(args.pivot_file) as f:
            pivot = json.load(f)
    else:
        if args.source_sheet_id is None and not args.data_source_id:
            die("ERROR: provide either --source-sheet-id (+ row/col bounds) or --data-source-id.")
        if args.dest_sheet_id is None:
            die("ERROR: --dest-sheet-id is required.")
        pivot: dict = {"valueLayout": args.value_layout}
        if args.data_source_id:
            pivot["dataSourceId"] = args.data_source_id
        else:
            if args.source_end_row is None or args.source_end_col is None:
                die("ERROR: --source-end-row and --source-end-col are required for grid sources.")
            pivot["source"] = {
                "sheetId": args.source_sheet_id,
                "startRowIndex": args.source_start_row,
                "endRowIndex": args.source_end_row,
                "startColumnIndex": args.source_start_col,
                "endColumnIndex": args.source_end_col,
            }
        rows = parse_json_arg("rows", args.rows)
        cols = parse_json_arg("columns", args.columns)
        vals = parse_json_arg("values", args.values)
        fspecs = parse_json_arg("filter-specs", args.filter_specs)
        if rows:
            pivot["rows"] = rows
        if cols:
            pivot["columns"] = cols
        if vals:
            pivot["values"] = vals
        if fspecs:
            pivot["filterSpecs"] = fspecs
        if not (rows or cols or vals):
            die("ERROR: a pivot needs at least one of --rows / --columns / --values.")

    anchor_sheet = args.dest_sheet_id if args.dest_sheet_id is not None else pivot.get("destSheetId")
    if anchor_sheet is None:
        die("ERROR: --dest-sheet-id missing (and not in --pivot-file).")
    anchor_row = args.dest_row if args.dest_row is not None else 0
    anchor_col = args.dest_col if args.dest_col is not None else 0

    request = {
        "updateCells": {
            "rows": [
                {"values": [{"pivotTable": pivot}]}
            ],
            "start": {
                "sheetId": anchor_sheet,
                "rowIndex": anchor_row,
                "columnIndex": anchor_col,
            },
            "fields": "pivotTable",
        }
    }

    svc = sheets_service()
    try:
        result = svc.spreadsheets().batchUpdate(
            spreadsheetId=args.spreadsheet_id, body={"requests": [request]}
        ).execute()
    except http_error_class() as e:
        die(f"Sheets API error: {e}")

    if args.json:
        print_json(result)
        return 0

    print(
        f"Pivot table written to sheetId {anchor_sheet} at row {anchor_row}, col {anchor_col}."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
