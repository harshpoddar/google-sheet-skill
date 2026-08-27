---
name: google-sheets
description: Read, list, create, and modify Google Sheets — list spreadsheets, create new ones, read/write/append cell values, build native tables, apply number formats, add conditional formatting, and create pivot tables via the Google Sheets v4 + Drive v3 APIs. Use whenever the user mentions a Google Sheet, spreadsheet, tab, range (A1 notation), pivot, conditional format, or asks to update/insert/format cells in Sheets. Supports both service-account and OAuth user credentials.
---

# Google Sheets skill

A toolbox of focused Python scripts that wrap the Google Sheets v4 API and Drive v3 API. Each capability is its own script under `scripts/`, sharing auth via `lib/auth.py`. Invoke a script with `python scripts/<name>.py --help` to see every flag inline.

## When to use this skill

Invoke when the user mentions any of:
- "Google Sheets", "spreadsheet", "tab", "Sheet1", A1 notation like `A1:C10`
- listing or finding sheets they own/share
- creating a new sheet, adding a tab, deleting a tab
- reading or writing cell values, formulas, CSV → Sheets
- appending rows to a log/table
- formatting cells (currency, percent, dates, bold/colors)
- conditional formatting / heatmaps / colorscales
- pivot tables, native Sheets tables, dropdowns, checkboxes

Do **not** use this skill for Excel `.xlsx` files (use a local pandas/openpyxl approach unless the user wants the file uploaded to Drive).

## Prerequisites

Before running anything, confirm credentials are configured. Pick one mode:

**A. Service account** (automation, headless):
```
export GOOGLE_APPLICATION_CREDENTIALS="/abs/path/service-account.json"
```
Limitation: the account only sees spreadsheets shared with its `client_email`. The user must share each target sheet.

**B. OAuth user** (access the user's own sheets without sharing each one):
```
export GOOGLE_OAUTH_CLIENT_SECRETS="/abs/path/client_secret.json"
python scripts/auth_login.py    # one-time browser consent
```
The refresh token is cached at `~/.config/google-sheet-skill/token.json` and re-used automatically afterwards.

If neither env var is set, every script prints full setup instructions and exits 1.

Install Python deps once:
```
pip install -r requirements.txt
```

## Script index

Run any script with `--help` for its full flag list. All scripts accept `--json` for machine-readable output.

| Capability | Script | Notes |
|---|---|---|
| Show first N spreadsheets, newest first | `scripts/list_spreadsheets.py` | Optional `--query <name>` to resolve names → IDs |
| Get tab IDs, sizes, named ranges | `scripts/get_metadata.py` | Run first whenever a later script needs `--sheet-id` |
| Create a spreadsheet (with tabs) | `scripts/create_spreadsheet.py` | Returns the spreadsheet ID + URL |
| Read cell values (one or many ranges) | `scripts/read_values.py` | `--csv` for CSV, `--render UNFORMATTED_VALUE` for raw numbers |
| Write/update cell values | `scripts/write_values.py` | Single range or `--batch-file`; CSV/JSON sources |
| Append rows to a table | `scripts/append_values.py` | `INSERT_ROWS` (default) or `OVERWRITE` |
| Add a native table (with column types) | `scripts/add_table.py` | TEXT / DOUBLE / PERCENT / DATE / DROPDOWN / BOOLEAN (checkbox) |
| Apply number/date format + cell styling | `scripts/format_numbers.py` | Combine `--type`/`--pattern` with bold/colors/alignment |
| Add conditional formatting rule | `scripts/conditional_format.py` | `--mode boolean` or `--mode gradient` |
| Create a pivot table | `scripts/create_pivot.py` | Rows/columns/values as JSON; date bucketing supported |
| Anything else (raw batchUpdate) | `scripts/batch_update.py` | Merge cells, add charts, find/replace, data validation, … |

## Workflow patterns

### 1) "What spreadsheets do I have?"
```
python scripts/list_spreadsheets.py
```
Default shows 10, newest first. Use `--limit`, `--query "<name>"` to filter.

### 2) Resolving a name to an ID
The user says "the budget sheet" — first resolve the ID:
```
python scripts/list_spreadsheets.py --query "budget"
```
If multiple matches, show the table and ask which one. Then use that ID for subsequent commands.

### 3) Anything that touches a specific tab
Most batch operations need the **numeric** `sheetId`, not the tab title. Always call `get_metadata.py` first:
```
python scripts/get_metadata.py <SPREADSHEET_ID>
```
Save the sheetId for the target tab and feed it to `--sheet-id`.

### 4) Append a row to a log sheet
```
python scripts/append_values.py <ID> 'Sheet1!A:A' \
  --values '[["2026-05-23","login","ok"]]'
```

### 5) Bulk import a CSV
```
python scripts/write_values.py <ID> 'Sheet1!A1' --csv-file data.csv
```

### 6) Format a column as currency, header row in bold + colored
```
# header row
python scripts/format_numbers.py <ID> --sheet-id 0 \
  --start-row 0 --end-row 1 --start-col 0 --end-col 5 \
  --bold --bg-color '#1f4e78' --text-color '#ffffff'

# currency on column D
python scripts/format_numbers.py <ID> --sheet-id 0 \
  --start-row 1 --end-row 1000 --start-col 3 --end-col 4 \
  --type CURRENCY --pattern '"$"#,##0.00'
```

### 7) Highlight overdue rows
```
python scripts/conditional_format.py <ID> --sheet-id 0 \
  --start-row 1 --end-row 1000 --start-col 0 --end-col 10 \
  --mode boolean --condition-type CUSTOM_FORMULA \
  --condition-values '=$F2="OVERDUE"' \
  --bg-color '#fce4e4' --text-bold
```

### 8) Heatmap on a metric column
```
python scripts/conditional_format.py <ID> --sheet-id 0 \
  --start-row 1 --end-row 1000 --start-col 6 --end-col 7 \
  --mode gradient \
  --min-color '#f4cccc' --mid-color '#fff2cc' --max-color '#d9ead3' \
  --min-type MIN --mid-type PERCENTILE --mid-value 50 --max-type MAX
```

### 9) Make a sortable table with a dropdown
```
python scripts/add_table.py <ID> --sheet-id 0 --name Tasks \
  --start-row 0 --end-row 100 --start-col 0 --end-col 4 \
  --columns '[
    {"name":"Task","type":"TEXT"},
    {"name":"Owner","type":"TEXT"},
    {"name":"Done","type":"BOOLEAN"},
    {"name":"Priority","type":"DROPDOWN","values":["P0","P1","P2"]}
  ]'
```

### 10) Pivot: revenue by region × month
1. `get_metadata.py` to find source sheetId and (if needed) create or pick a destination tab.
2. Build the pivot:
```
python scripts/create_pivot.py <ID> \
  --source-sheet-id 0 --source-end-row 5000 --source-end-col 6 \
  --dest-sheet-id 1 --dest-row 0 --dest-col 0 \
  --rows    '[{"sourceColumnOffset":2,"sortOrder":"ASCENDING","showTotals":true}]' \
  --columns '[{"sourceColumnOffset":0,"groupRule":{"dateTimeRule":{"type":"YEAR_MONTH"}}}]' \
  --values  '[{"summarizeFunction":"SUM","sourceColumnOffset":4,"name":"Revenue"}]'
```

### 11) Anything the dedicated scripts don't cover
Use `batch_update.py` and hand it a raw `requests` array (Sheets v4 reference). Examples — add a sheet, merge cells, find/replace, set basic filter, add data validation, insert chart, sort range.

```
python scripts/batch_update.py <ID> --requests '[{"addSheet":{"properties":{"title":"Q2"}}}]'
```

## A1 ranges and half-open indices

- `values.*` endpoints accept **A1 notation**: `Sheet1!A1:C10`, `Sheet1!A:A`, `'My Sheet'!B2`.
- `batchUpdate` requests (including all formatting, tables, conditional, pivot) use **half-open numeric indices** on a `GridRange`: `startRowIndex` inclusive, `endRowIndex` exclusive. Columns the same way. `A1:C3` ↔ rows 0..3, cols 0..3.

## Output conventions

- Default human-readable summary on stdout.
- `--json` on any script emits the raw API response — pipe through `jq` or parse it.
- Errors go to stderr with a non-zero exit code. Auth-setup and missing-dep errors print actionable instructions and a one-line `export` command to copy.

## Caveats

- Service account mode cannot see sheets that have not been shared with `client_email`. `list_spreadsheets.py` will appear empty if nothing is shared — that is the most common "why don't I see anything?" issue.
- Sheets API rate limits: ~60 read & 60 write requests per minute per user per project (raise via Cloud Console quota page if hit).
- A "table" (`add_table.py`) is the new structured-tables feature, distinct from a regular range. Tables auto-extend and can drive dropdowns/checkboxes natively.
- `valueInputOption=USER_ENTERED` parses formulas and dates as if a user typed them (recommended); `RAW` stores values verbatim.
