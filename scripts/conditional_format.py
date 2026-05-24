#!/usr/bin/env python3
"""Add a conditional formatting rule to a range.

Two modes:

  --mode boolean   : apply a fixed format when a condition is met
  --mode gradient  : 2- or 3-point colorscale interpolated across values

BooleanCondition types supported (pass with --condition-type):
  NUMBER_GREATER, NUMBER_GREATER_THAN_EQ, NUMBER_LESS, NUMBER_LESS_THAN_EQ,
  NUMBER_EQ, NUMBER_NOT_EQ, NUMBER_BETWEEN, NUMBER_NOT_BETWEEN,
  TEXT_CONTAINS, TEXT_NOT_CONTAINS, TEXT_STARTS_WITH, TEXT_ENDS_WITH,
  TEXT_EQ, TEXT_IS_EMAIL, TEXT_IS_URL,
  DATE_EQ, DATE_BEFORE, DATE_AFTER, DATE_ON_OR_BEFORE, DATE_ON_OR_AFTER,
  DATE_BETWEEN, DATE_NOT_BETWEEN, DATE_IS_VALID,
  ONE_OF_RANGE, ONE_OF_LIST, BLANK, NOT_BLANK, CUSTOM_FORMULA, BOOLEAN

--condition-values arguments are forwarded as BooleanCondition.values
(each becomes {"userEnteredValue": <value>}). For relative dates with
DATE_*, pass a relativeDate token like "PAST_WEEK" instead.

Gradient interpolation point types: MIN, MAX, NUMBER, PERCENT, PERCENTILE.
For NUMBER/PERCENT/PERCENTILE pass a corresponding --min-value etc.

Examples:
  # Boolean: highlight cells > 100 in red bg
  python conditional_format.py <ID> --sheet-id 0 \\
      --start-row 1 --end-row 1000 --start-col 4 --end-col 5 \\
      --mode boolean --condition-type NUMBER_GREATER --condition-values 100 \\
      --bg-color '#fce4e4' --text-bold

  # Boolean: custom formula (entire row red if column F == "OVERDUE")
  python conditional_format.py <ID> --sheet-id 0 \\
      --start-row 1 --end-row 1000 --start-col 0 --end-col 10 \\
      --mode boolean --condition-type CUSTOM_FORMULA \\
      --condition-values '=$F2="OVERDUE"' --bg-color '#fce4e4'

  # 3-color gradient on column G
  python conditional_format.py <ID> --sheet-id 0 \\
      --start-row 1 --end-row 1000 --start-col 6 --end-col 7 \\
      --mode gradient \\
      --min-color '#f4cccc' --mid-color '#fff2cc' --max-color '#d9ead3' \\
      --min-type MIN --mid-type PERCENTILE --mid-value 50 --max-type MAX

  # Two-point (skip midpoint)
  python conditional_format.py <ID> --sheet-id 0 \\
      --start-row 1 --end-row 1000 --start-col 6 --end-col 7 \\
      --mode gradient --no-midpoint \\
      --min-color '#ffffff' --max-color '#34a853' \\
      --min-type NUMBER --min-value 0 --max-type NUMBER --max-value 100
"""
from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib.auth import sheets_service, http_error_class  # noqa: E402
from lib.utils import die, hex_to_color, hex_to_color_style, print_json  # noqa: E402

POINT_TYPES = ["MIN", "MAX", "NUMBER", "PERCENT", "PERCENTILE"]


def build_boolean_format(args) -> dict:
    fmt: dict = {}
    if args.bg_color:
        fmt["backgroundColor"] = hex_to_color(args.bg_color)
        fmt["backgroundColorStyle"] = hex_to_color_style(args.bg_color)
    tf: dict = {}
    if args.text_bold:
        tf["bold"] = True
    if args.text_italic:
        tf["italic"] = True
    if args.text_underline:
        tf["underline"] = True
    if args.text_strikethrough:
        tf["strikethrough"] = True
    if args.text_color:
        tf["foregroundColor"] = hex_to_color(args.text_color)
        tf["foregroundColorStyle"] = hex_to_color_style(args.text_color)
    if tf:
        fmt["textFormat"] = tf
    if not fmt:
        die("ERROR: boolean mode needs at least one of --bg-color / --text-color / --text-bold / ...")
    return fmt


def build_interpolation_point(color_hex: str, ptype: str, value: str | None) -> dict:
    point: dict = {
        "color": hex_to_color(color_hex),
        "colorStyle": hex_to_color_style(color_hex),
        "type": ptype,
    }
    if ptype in ("NUMBER", "PERCENT", "PERCENTILE"):
        if value is None:
            die(f"ERROR: --*-value is required when --*-type is {ptype}.")
        point["value"] = str(value)
    return point


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("spreadsheet_id")
    p.add_argument("--sheet-id", type=int, required=True)
    p.add_argument("--start-row", type=int, required=True)
    p.add_argument("--end-row", type=int, required=True)
    p.add_argument("--start-col", type=int, required=True)
    p.add_argument("--end-col", type=int, required=True)
    p.add_argument("--mode", choices=["boolean", "gradient"], required=True)
    p.add_argument("--index", type=int, default=0, help="Position among existing rules (0 = top).")

    b = p.add_argument_group("boolean rule")
    b.add_argument("--condition-type", help="BooleanCondition.type.")
    b.add_argument("--condition-values", nargs="*", default=[], help="ConditionValue.userEnteredValue list.")
    b.add_argument("--condition-relative-date", help='Use ConditionValue.relativeDate (e.g. "PAST_WEEK").')
    b.add_argument("--bg-color", help='Hex color, e.g. "#ffcccc".')
    b.add_argument("--text-color", help="Hex color for the text.")
    b.add_argument("--text-bold", action="store_true")
    b.add_argument("--text-italic", action="store_true")
    b.add_argument("--text-underline", action="store_true")
    b.add_argument("--text-strikethrough", action="store_true")

    g = p.add_argument_group("gradient rule")
    g.add_argument("--min-color", default="#ffffff")
    g.add_argument("--mid-color", default="#fff2cc")
    g.add_argument("--max-color", default="#34a853")
    g.add_argument("--min-type", choices=POINT_TYPES, default="MIN")
    g.add_argument("--mid-type", choices=POINT_TYPES, default="PERCENTILE")
    g.add_argument("--max-type", choices=POINT_TYPES, default="MAX")
    g.add_argument("--min-value", default=None)
    g.add_argument("--mid-value", default="50")
    g.add_argument("--max-value", default=None)
    g.add_argument("--no-midpoint", action="store_true", help="Use a 2-point scale.")

    p.add_argument("--json", action="store_true")
    args = p.parse_args()

    rng = {
        "sheetId": args.sheet_id,
        "startRowIndex": args.start_row,
        "endRowIndex": args.end_row,
        "startColumnIndex": args.start_col,
        "endColumnIndex": args.end_col,
    }

    if args.mode == "boolean":
        if not args.condition_type:
            die("ERROR: --condition-type is required for boolean mode.")
        cond: dict = {"type": args.condition_type}
        cvs = []
        for v in args.condition_values:
            cvs.append({"userEnteredValue": v})
        if args.condition_relative_date:
            cvs.append({"relativeDate": args.condition_relative_date})
        if cvs:
            cond["values"] = cvs
        rule = {
            "ranges": [rng],
            "booleanRule": {
                "condition": cond,
                "format": build_boolean_format(args),
            },
        }
    else:  # gradient
        gradient: dict = {
            "minpoint": build_interpolation_point(args.min_color, args.min_type, args.min_value),
            "maxpoint": build_interpolation_point(args.max_color, args.max_type, args.max_value),
        }
        if not args.no_midpoint:
            gradient["midpoint"] = build_interpolation_point(
                args.mid_color, args.mid_type, args.mid_value
            )
        rule = {"ranges": [rng], "gradientRule": gradient}

    request = {"addConditionalFormatRule": {"rule": rule, "index": args.index}}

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
        f"Added conditional format rule (mode={args.mode}, index={args.index}) on "
        f"sheetId {args.sheet_id}, rows {args.start_row}..{args.end_row}, "
        f"cols {args.start_col}..{args.end_col}."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
