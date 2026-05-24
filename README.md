# Google Sheet Skill

A Claude Code skill for turning plain-English spreadsheet requests into real Google Sheets work: reading data, writing formulas, formatting tabs, creating pivots, and producing analysis inside the sheet.

Instead of asking Claude Code to manually reinvent the Google Sheets API every time, install this skill and give it business instructions like:

> “Open my Q2 acquisition sheet, find which channels are wasting budget, add KPI columns, format the risky rows, create a pivot by month, and write recommendations in a new tab.”

## What it looks like in Claude Code

Give Claude Code a normal instruction. The skill handles spreadsheet lookup, values reads/writes, formatting, pivots, and raw Sheets API updates behind the scenes.

![Claude Code instruction and result](docs/images/claude-code-instruction.svg)

Example prompt:

```text
Use the google-sheets skill.
Find my “Q2 Acquisition” spreadsheet.
Analyze spend, leads, SQLs, revenue, CAC and conversion by channel.
Add calculated KPI columns, color-code risky channels, create a pivot summary,
and write a short recommendation tab with what to scale, pause, and fix.
```

Claude Code can then run the skill scripts to:

1. resolve the spreadsheet name to an ID
2. read the raw data range
3. calculate KPIs like CAC, conversion rate, and revenue efficiency
4. write new analysis columns back to the sheet
5. apply conditional formatting for risks/opportunities
6. create a pivot table tab
7. write a recommendation summary tab

## Example output in Google Sheets

Here is the kind of finished sheet this skill enables from one high-level instruction:

![Spreadsheet analysis screenshot](docs/images/spreadsheet-analysis.svg)

In this example, Claude Code used the skill to turn raw acquisition rows into:

- channel-level KPI columns
- CAC and SQL conversion calculations
- color-coded opportunity/risk labels
- a pivot-style summary
- specific recommendations: scale Newsletter + Partners, pause Events, improve Webinar nurture

## What this repo does

This skill wraps the **Google Sheets v4 API** and **Google Drive v3 API** into focused Python scripts that can:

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

This skill keeps that complexity in one place so Claude Code can focus on the actual outcome: clean spreadsheets and useful analysis.

## Quickstart

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure authentication

Choose one authentication mode.

#### Option A: Service account

Best for headless automation.

```bash
export GOOGLE_APPLICATION_CREDENTIALS="/abs/path/service-account.json"
```

Important: share the target spreadsheet with the service account `client_email`, otherwise it will not appear in list/search results.

#### Option B: OAuth user login

Best when Claude Code should access the user’s own Google Sheets.

```bash
export GOOGLE_OAUTH_CLIENT_SECRETS="/abs/path/client_secret.json"
python scripts/auth_login.py
```

The refresh token is cached locally at:

```text
~/.config/google-sheet-skill/token.json
```

Do **not** commit credential or token files.

### 3. Ask Claude Code to use the skill

```text
Use the google-sheets skill to find my “Revenue Forecast” spreadsheet.
Read the Assumptions and Actuals tabs.
Create a Variance Analysis tab showing forecast vs actual by month,
highlight misses above 10%, and write the top 5 causes in a Summary tab.
```

## Claude Code instruction examples

### Sales pipeline cleanup

```text
Use the google-sheets skill.
Open the “Enterprise Pipeline” spreadsheet.
Find duplicate company rows, normalize stage names, add a weighted pipeline column,
create a pivot by owner and stage, and highlight deals untouched for 30+ days.
```

### Marketing performance analysis

```text
Use the google-sheets skill.
Open “Paid Marketing Q2”.
Calculate CAC, SQL conversion, ROAS, and revenue per lead by channel.
Color-code channels as Scale, Watch, or Pause.
Create a Recommendations tab with budget moves for next month.
```

### Ops tracker formatting

```text
Use the google-sheets skill.
Create a clean tracker from this CSV.
Make it a native Google Sheets table, add dropdowns for Priority and Status,
checkboxes for Done, freeze the header, and add conditional formatting for overdue tasks.
```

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

## Direct script examples

Claude Code normally calls these for you, but they are useful for testing.

### Find a spreadsheet

```bash
python scripts/list_spreadsheets.py --query pipeline
```

### Create a spreadsheet and write values

```bash
python scripts/create_spreadsheet.py "Launch Metrics" --tabs Raw Dashboard

python scripts/write_values.py 1NewSheetId 'Raw!A1' \
  --values '[["Date","Signups"],["2026-05-24",128]]'
```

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

### Format a header row

```bash
python scripts/format_numbers.py <SPREADSHEET_ID> --sheet-id 0 \
  --start-row 0 --end-row 1 --start-col 0 --end-col 5 \
  --bold --bg-color '#1f4e78' --text-color '#ffffff'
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
