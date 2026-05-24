#!/usr/bin/env python3
"""Apply a number/date/time format to a range, and optionally style colors+fonts.

Uses repeatCell with a userEnteredFormat. Format type + pattern follow the
Sheets API "Date and Number Formats" reference.

type choices:
  TEXT, NUMBER, PERCENT, CURRENCY, DATE, TIME, DATE_TIME, SCIENTIFIC

Common patterns:
  Number      "0", "0.00", "#,##0", "#,##0.00", "#,##0;(#,##0)"
  Currency    "[$$-409]#,##0.00", "$#,##0.00", "[$€-2] #,##0.00"
  Percent     "0%", "0.00%", "##0.0%;[Red]-##0.0%"
  Scientific  "0.00E+00"
  Date        "yyyy-mm-dd", "mmm d, yyyy", "ddd mmm dd yyyy"
  Time        "hh:mm AM/PM", "[hh]:mm:ss"
  Date+Time   "yyyy-mm-dd hh:mm:ss"

Examples:
  # Currency on D2:D
  python format_numbers.py <ID> --sheet-id 0 \\
      --start-row 1 --end-row 1000 --start-col 3 --end-col 4 \\
      --type CURRENCY --pattern '"$"#,##0.00'

  # Percent with red negatives
  python format_numbers.py <ID> --sheet-id 0 \\
      --start-row 1 --end-row 1000 --start-col 5 --end-col 6 \\
      --type PERCENT --pattern '0.00%;[Red]-0.00%'

  # Bold header row with background color, no number format change
  python format_numbers.py <ID> --sheet-id 0 \\
      --start-row 0 --end-row 1 --start-col 0 --end-col 10 \\
      --bold --bg-color '#1f4e78' --text-color '#ffffff'

  # ISO date format
  python format_numbers.py <ID> --sheet-id 0 \\
      --start-row 1 --end-row 1000 --start-col 0 --end-col 1 \\
      --type DATE --pattern 'yyyy-mm-dd'

Run get_metadata.py first to discover sheetId.
"""
from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib.auth import sheets_service, http_error_class  # noqa: E402
from lib.utils import die, hex_to_color, print_json  # noqa: E402

NUMBER_TYPES = ["TEXT", "NUMBER", "PERCENT", "CURRENCY", "DATE", "TIME", "DATE_TIME", "SCIENTIFIC"]
H_ALIGNS = ["LEFT", "CENTER", "RIGHT"]
V_ALIGNS = ["TOP", "MIDDLE", "BOTTOM"]
WRAP_STRATEGIES = ["OVERFLOW_CELL", "LEGACY_WRAP", "CLIP", "WRAP"]


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("spreadsheet_id")
    p.add_argument("--sheet-id", type=int, required=True)
    p.add_argument("--start-row", type=int, required=True)
    p.add_argument("--end-row", type=int, required=True, help="Exclusive (half-open).")
    p.add_argument("--start-col", type=int, required=True)
    p.add_argument("--end-col", type=int, required=True, help="Exclusive (half-open).")

    nf = p.add_argument_group("number format")
    nf.add_argument("--type", choices=NUMBER_TYPES, help="numberFormat.type")
    nf.add_argument("--pattern", help='numberFormat.pattern, e.g. "$"#,##0.00')

    fnt = p.add_argument_group("font / text")
    fnt.add_argument("--bold", action="store_true")
    fnt.add_argument("--italic", action="store_true")
    fnt.add_argument("--underline", action="store_true")
    fnt.add_argument("--strikethrough", action="store_true")
    fnt.add_argument("--font-family", default=None)
    fnt.add_argument("--font-size", type=int, default=None)
    fnt.add_argument("--text-color", default=None, help='Hex like "#ffffff".')

    bg = p.add_argument_group("cell background")
    bg.add_argument("--bg-color", default=None, help='Hex like "#1f4e78".')

    align = p.add_argument_group("alignment")
    align.add_argument("--h-align", choices=H_ALIGNS)
    align.add_argument("--v-align", choices=V_ALIGNS)
    align.add_argument("--wrap", choices=WRAP_STRATEGIES)

    p.add_argument("--json", action="store_true")
    args = p.parse_args()

    cell_format: dict = {}
    fields: list[str] = []

    if args.type or args.pattern:
        nf_obj: dict = {}
        if args.type:
            nf_obj["type"] = args.type
        if args.pattern:
            nf_obj["pattern"] = args.pattern
        cell_format["numberFormat"] = nf_obj
        fields.append("userEnteredFormat.numberFormat")

    text_format: dict = {}
    if args.bold:
        text_format["bold"] = True
    if args.italic:
        text_format["italic"] = True
    if args.underline:
        text_format["underline"] = True
    if args.strikethrough:
        text_format["strikethrough"] = True
    if args.font_family:
        text_format["fontFamily"] = args.font_family
    if args.font_size:
        text_format["fontSize"] = args.font_size
    if args.text_color:
        text_format["foregroundColor"] = hex_to_color(args.text_color)
        text_format["foregroundColorStyle"] = {"rgbColor": hex_to_color(args.text_color)}
    if text_format:
        cell_format["textFormat"] = text_format
        fields.append("userEnteredFormat.textFormat")

    if args.bg_color:
        cell_format["backgroundColor"] = hex_to_color(args.bg_color)
        cell_format["backgroundColorStyle"] = {"rgbColor": hex_to_color(args.bg_color)}
        fields.append("userEnteredFormat.backgroundColor")
        fields.append("userEnteredFormat.backgroundColorStyle")

    if args.h_align:
        cell_format["horizontalAlignment"] = args.h_align
        fields.append("userEnteredFormat.horizontalAlignment")
    if args.v_align:
        cell_format["verticalAlignment"] = args.v_align
        fields.append("userEnteredFormat.verticalAlignment")
    if args.wrap:
        cell_format["wrapStrategy"] = args.wrap
        fields.append("userEnteredFormat.wrapStrategy")

    if not cell_format:
        die("ERROR: nothing to apply. Pass --type/--pattern and/or font/color/alignment flags.")

    request = {
        "repeatCell": {
            "range": {
                "sheetId": args.sheet_id,
                "startRowIndex": args.start_row,
                "endRowIndex": args.end_row,
                "startColumnIndex": args.start_col,
                "endColumnIndex": args.end_col,
            },
            "cell": {"userEnteredFormat": cell_format},
            "fields": ",".join(fields),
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
        f"Applied formatting to rows {args.start_row}..{args.end_row}, "
        f"cols {args.start_col}..{args.end_col} on sheetId {args.sheet_id}."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
