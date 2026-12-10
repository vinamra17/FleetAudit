# FleetAudit

**An IT asset reconciliation dashboard.** Compare an asset register with a mobile device management (MDM) export, review discrepancies, and see which help desk issues recur most often.

![FleetAudit dashboard showing the fictional device audit](docs/dashboard.png)
## Run locally

Use Python 3.12 (the version tested here). Extract the ZIP, open a terminal in the folder containing `app.py`, then run:

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 127.0.0.1
```

On Windows PowerShell, activate with `.\.venv\Scripts\Activate.ps1` instead of `source`. On Mac, use `python3` for the first command if `python` isn't available. Open the local URL printed in the terminal.

## Take a 60-second tour

1. Start in **Demo data**. It loads fictional devices and tickets automatically.
2. Search for **A002**. The two exports disagree about the owner, and the MDM export lists the patch status as pending.
3. Download the filtered findings, then open **Support trends** to see the most common help desk categories.
4. Open **Triage runbook** for a checklist that turns a finding into a support follow-up.

## Use your own exports

Switch to **Upload CSVs**. Both inventory files are required; tickets are optional. Use UTF-8 with the headers below (case and surrounding spaces are ignored). Extra columns are ignored by the audit. Blank fields other than the identifier can be reviewed as missing data. Files are limited to 5 MiB and 25,000 rows each.

| Export | Required header row |
| --- | --- |
| Asset inventory | `serial,owner,location,os` |
| MDM | `serial,owner,location,os,patch_status` |
| Help desk | `category` |

Examples are in `data/` and available in the app. Keep serial numbers as text in spreadsheets so leading zeros survive export.

## How it works

- `audit.py` validates each CSV and groups rows by serial. Trimming and uppercasing serials makes matching consistent without converting identifiers to numbers.
- When both exports contain exactly one row for a serial, FleetAudit compares owner, location, and OS. Duplicate serials are flagged and never matched arbitrarily. It also highlights devices found in only one export.
- Patch flags reflect the **reported** MDM status, not a live patch check. The demo treats `compliant`, `up to date`, `up-to-date`, and `patched` as compliant. Unknown and pending values go to review. Adapt these mappings to your export before interpreting findings.
- `app.py` turns findings into a filterable review queue and summarizes support workload by category. CSV downloads use the same rows and protect formula-like text before writing it to a spreadsheet-compatible file.

## Verify and publish

Run `python -m unittest discover -s tests -v` after installing dependencies. The suite covers CSV validation, matching, duplicates, discrepancies, exports, and dashboard states. The included GitHub Actions workflow runs the same tests on a push or pull request. Upload the project contents, including the hidden `.github` and `.streamlit` folders, to preserve CI and the theme. Do not commit real exports or reports.

## Scope

This is a portfolio project, not a production MDM integration. No API keys, accounts, database, telemetry, or live device access are needed. It does not persist uploaded files to disk or modify endpoints. Run it locally, use only authorized records, and treat exported reports as potentially sensitive. The findings are review leads, not confirmed incidents.
