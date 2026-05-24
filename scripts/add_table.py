#!/usr/bin/env python3
"""Add a native Sheets table over a range (Tables = the new structured tables feature).

A table needs:
  - a name
  - a rectangular range (sheetId + start/end row/col, half-open like Sheets API)
  - column properties: name + type per column

Column types:
  TEXT, DOUBLE, PERCENT, DATE, TIME, DATE_TIME, DROPDOWN, CHECKBOX,
  CURRENCY (USD by default; pass --columns with full json for custom), FILES_CHIP,
  PEOPLE_CHIP, FINANCE_CHIP, RATINGS_CHIP

Dropdown columns may include a values list and (optionally) per-value colors.

Examples:
  # simple table with named columns
  python add_table.py <ID> --sheet-id 0 --name Tasks \\
      --start-row 0 --end-row 100 --start-col 0 --end-col 4 \\
      --columns '[
        {"name":"Task","type":"TEXT"},
        {"name":"Owner","type":"TEXT"},
        {"name":"Done","type":"CHECKBOX"},
        {"name":"Priority","type":"DROPDOWN","values":["P0","P1","P2"]}
      ]'

  # full schema from file (lets you set every Sheets API field on each column)
  python add_table.py <ID> --sheet-id 0 --name Inventory \\
      --start-row 0 --end-row 50 --start-col 0 --end-col 6 \\
      --columns-file inventory_cols.json

Get sheetId first with:  python get_metadata.py <ID>
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib.auth import sheets_service, http_error_class  # noqa: E402
from lib.utils import die, load_json_arg, print_json  # noqa: E402


def build_column_properties(cols: list[dict]) -> list[dict]:
    out = []
    for i, col in enumerate(cols):
        if not isinstance(col, dict) or "name" not in col:
            die(f"ERROR: column {i} must be an object with at least a 'name': {col!r}")
        cp: dict = {
            "columnIndex": col.get("columnIndex", i),
            "columnName": col["name"],
            "columnType": col.get("type", "TEXT"),
        }
        if col.get("type") == "DROPDOWN" and "values" in col:
            cp["dataValidationRule"] = {
                "condition": {
                    "type": "ONE_OF_LIST",
                    "values": [{"userEnteredValue": str(v)} for v in col["values"]],
                },
                "showCustomUi": True,
                "strict": col.get("strict", True),
            }
        # passthrough for advanced fields
        for k in ("dataValidationRule",):
            if k in col and k not in cp:
                cp[k] = col[k]
        out.append(cp)
    return out


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("spreadsheet_id")
    p.add_argument("--sheet-id", type=int, required=True, help="Numeric sheetId (NOT tab title).")
    p.add_argument("--name", required=True, help="Table display name.")
    p.add_argument("--table-id", default=None, help="Optional client-set tableId; auto-generated if absent.")
    p.add_argument("--start-row", type=int, default=0)
    p.add_argument("--end-row", type=int, required=True, help="Exclusive end row (half-open).")
    p.add_argument("--start-col", type=int, default=0)
    p.add_argument("--end-col", type=int, required=True, help="Exclusive end col (half-open).")
    p.add_argument("--columns", help="Inline JSON array of column defs.")
    p.add_argument("--columns-file", help="Path to JSON file with column defs.")
    p.add_argument("--rows-properties", help="Inline JSON for rowsProperties (footer rows, etc.).")
    p.add_argument("--json", action="store_true")
    args = p.parse_args()

    cols = load_json_arg(args.columns, args.columns_file, "columns")
    if not isinstance(cols, list):
        die("ERROR: --columns must decode to a JSON array.")
    column_properties = build_column_properties(cols)

    table_obj = {
        "tableId": args.table_id or uuid.uuid4().hex,
        "name": args.name,
        "range": {
            "sheetId": args.sheet_id,
            "startRowIndex": args.start_row,
            "endRowIndex": args.end_row,
            "startColumnIndex": args.start_col,
            "endColumnIndex": args.end_col,
        },
        "columnProperties": column_properties,
    }
    if args.rows_properties:
        table_obj["rowsProperties"] = json.loads(args.rows_properties)

    request = {"addTable": {"table": table_obj}}

    svc = sheets_service()
    try:
        result = svc.spreadsheets().batchUpdate(
            spreadsheetId=args.spreadsheet_id,
            body={"requests": [request]},
        ).execute()
    except http_error_class() as e:
        die(f"Sheets API error: {e}")

    if args.json:
        print_json(result)
        return 0

    rep = (result.get("replies") or [{}])[0].get("addTable", {})
    tbl = rep.get("table", {})
    print(f"Added table '{tbl.get('name', args.name)}' (tableId={tbl.get('tableId','?')}).")
    print(f"  Columns: {len(column_properties)}  Range rows {args.start_row}..{args.end_row}, cols {args.start_col}..{args.end_col}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
