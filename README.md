# Google Sheet Skill

A Claude/OpenClaw-compatible skill for reading, creating, updating, formatting, and analyzing Google Sheets from small focused Python scripts.

Use it when an assistant needs to work with Google Sheets reliably instead of hand-writing one-off API code every time.

## What this repo does

This skill wraps the **Google Sheets v4 API** and **Google Drive v3 API** into composable CLI scripts that can:

- list and resolve spreadsheets by name
- create spreadsheets and tabs
- read, write, and append values
- import CSV/JSON data
- apply number/date formats and header styling
- add conditional formatting and heatmaps
- create native Google Sheets tables with dropdowns/checkboxes
- build pivot tables
- run raw `batchUpdate` requests for advanced Sheets features

## Why it exists

Google Sheets automation usually gets messy fast: authentication boilerplate, spreadsheet IDs, tab IDs, A1 ranges, half-open grid indices, and different APIs for values vs formatting.

This skill keeps that complexity in one place so an agent can do the useful part quickly:

> “Find my pipeline sheet, append today’s leads, format the new rows, and create a pivot by source.”

## Example workflow

### 1. Find the spreadsheet

![List spreadsheets screenshot](docs/images/list-spreadsheets.svg)

```bash
python scripts/list_spreadsheets.py --query pipeline
```

### 2. Create or update data

![Create and write screenshot](docs/images/create-and-write.svg)

```bash
python scripts/create_spreadsheet.py "Launch Metrics" --tabs Raw Dashboard

python scripts/write_values.py 1NewSheetId 'Raw!A1' \
  --values '[["Date","Signups"],["2026-05-24",128]]'
```

### 3. Format, highlight, and summarize

![Format and pivot screenshot](docs/images/format-and-pivot.svg)

```bash
python scripts/format_numbers.py 1NewSheetId --sheet-id 0 \
  --start-row 0 --end-row 1 --start-col 0 --end-col 5 \
  --bold --bg-color '#1f4e78' --text-color '#ffffff'

python scripts/conditional_format.py 1NewSheetId --sheet-id 0 \
  --start-row 1 --end-row 1000 --start-col 4 --end-col 5 \
  --mode gradient

python scripts/create_pivot.py 1NewSheetId \
  --source-sheet-id 0 --dest-sheet-id 1 \
  --rows '[{"sourceColumnOffset":2,"sortOrder":"ASCENDING","showTotals":true}]' \
  --values '[{"summarizeFunction":"SUM","sourceColumnOffset":4,"name":"Revenue"}]'
```

## Installation

```bash
pip install -r requirements.txt
```

## Authentication

Choose one authentication mode.

### Option A: Service account

Best for headless automation.

```bash
export GOOGLE_APPLICATION_CREDENTIALS="/abs/path/service-account.json"
```

Important: share the target spreadsheet with the service account `client_email`, otherwise it will not appear in list/search results.

### Option B: OAuth user login

Best when the agent should access the user’s own Google Sheets.

```bash
export GOOGLE_OAUTH_CLIENT_SECRETS="/abs/path/client_secret.json"
python scripts/auth_login.py
```

The refresh token is cached locally at:

```text
~/.config/google-sheet-skill/token.json
```

Do **not** commit credential or token files.

## Script index

| Capability | Script |
|---|---|
| List spreadsheets | `scripts/list_spreadsheets.py` |
| Get spreadsheet metadata and numeric tab IDs | `scripts/get_metadata.py` |
| Create spreadsheets | `scripts/create_spreadsheet.py` |
| Read values | `scripts/read_values.py` |
| Write values | `scripts/write_values.py` |
| Append rows | `scripts/append_values.py` |
| Add native Sheets tables | `scripts/add_table.py` |
| Format numbers, dates, colors, alignment | `scripts/format_numbers.py` |
| Add conditional formatting | `scripts/conditional_format.py` |
| Create pivot tables | `scripts/create_pivot.py` |
| Send raw Sheets `batchUpdate` requests | `scripts/batch_update.py` |
| Run OAuth login | `scripts/auth_login.py` |

Every script supports:

```bash
python scripts/<name>.py --help
```

Many scripts also support `--json` for machine-readable output.

## Common use cases

### Append a row to a tracker

```bash
python scripts/append_values.py <SPREADSHEET_ID> 'Sheet1!A:A' \
  --values '[["2026-05-24","lead sourced","ok"]]'
```

### Import a CSV

```bash
python scripts/write_values.py <SPREADSHEET_ID> 'Raw!A1' --csv-file data.csv
```

### Read a range as CSV

```bash
python scripts/read_values.py <SPREADSHEET_ID> 'Raw!A1:E50' --csv
```

### Add a native table with dropdowns and checkboxes

```bash
python scripts/add_table.py <SPREADSHEET_ID> --sheet-id 0 --name Tasks \
  --start-row 0 --end-row 100 --start-col 0 --end-col 4 \
  --columns '[
    {"name":"Task","type":"TEXT"},
    {"name":"Owner","type":"TEXT"},
    {"name":"Done","type":"CHECKBOX"},
    {"name":"Priority","type":"DROPDOWN","values":["P0","P1","P2"]}
  ]'
```

## Notes for agents

- Use A1 notation for value operations: `Sheet1!A1:C10`.
- Use numeric half-open indices for formatting/table/pivot operations.
- Call `get_metadata.py` before operations that need `--sheet-id`.
- Prefer `USER_ENTERED` for natural formulas/dates; use `RAW` only when exact literal values matter.
- If list/search returns nothing in service-account mode, the sheet probably has not been shared with the service account.

## Security

This repo intentionally does not include credentials. Keep these out of git:

- `client_secret.json`
- service-account JSON files
- OAuth token files
- `.env` files

The included `.gitignore` excludes common Python build/cache files and local env files.
