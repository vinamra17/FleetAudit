# FleetAudit

Compare asset inventory and mobile device management (MDM) exports by serial number. Flag missing devices, duplicates, mismatched records, and reported patch statuses that need review.

## Run locally

With Python 3.12, open a terminal in the folder containing `app.py`:

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 127.0.0.1
```

On Windows PowerShell, use `.\.venv\Scripts\Activate.ps1` for the activation step. Open the local URL printed in the terminal.

## Use your own data

1. **Export both inventories.** Export the same group of devices from your asset register and MDM. Save copies as UTF-8 CSVs.
2. **Match the headers.** Rename your columns to match the table below. For example, rename `Serial Number` to `serial` and `Assigned To` to `owner`. Use the same device serial in both files, not an asset tag, and keep leading zeros. Find [examples in `data/`](data/) or download templates in the app.

   | File | Required CSV headers |
   | --- | --- |
   | Asset inventory | `serial,owner,location,os` |
   | MDM export | `serial,owner,location,os,patch_status` |
   | Help desk tickets (optional) | `category` |

3. **Check your patch labels.** FleetAudit recognizes `compliant`, `up to date`, `up-to-date`, and `patched` as compliant. Map equivalent labels before uploading; leave unknown statuses as-is for review.
4. **Upload and review.** In the app, select **Upload CSVs** and add both inventory files. Add a tickets CSV if you want **Support trends**. Each file can be up to 5 MiB or 25,000 rows, whichever limit you hit first.
5. **Export the results.** In **Audit findings**, filter by serial, severity, or rule, then select **Download filtered findings**.

FleetAudit reads the exports you provide. It does not connect to or modify devices, or independently verify patches. Use only data you're authorized to handle and keep real exports out of GitHub.

![Demo dashboard with fictional records](docs/dashboard.png)

Tests: `python -m unittest discover -s tests -v`
