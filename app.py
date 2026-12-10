"""FleetAudit dashboard. Run with: streamlit run app.py"""
from dataclasses import asdict
from pathlib import Path

import pandas as pd
import streamlit as st

from audit import InputError, SEVERITY, csv_bytes, findings_csv, read_csv, reconcile, ticket_counts

BASE = Path(__file__).resolve().parent
SOURCES = {"assets": "Asset inventory", "mdm": "MDM export", "tickets": "Help desk tickets"}
st.set_page_config(page_title="FleetAudit", page_icon="🛡️", layout="wide")

# Static styling only. Uploaded strings never pass through HTML.
st.markdown("""
<style>
.block-container {max-width: 1240px; padding-top: 4.25rem; padding-bottom: 2rem;}
.fleet-hero {border:1px solid #2b4050; border-radius:20px; padding:24px 28px;
background:radial-gradient(ellipse at top right,#183c42 0,transparent 62%),#131d2a; margin-bottom:20px}
.fleet-tag {font-size:.73rem; color:#87edcd; font-weight:750; letter-spacing:.16em}
.fleet-hero strong {display:block; font-size:clamp(2rem,5vw,3.2rem);
letter-spacing:-.045em; color:#f4fbff; line-height:1.25; margin:.3rem 0}
.fleet-hero p {color:#b9cbd9; margin:0; font-size:.95rem}
</style>
<div class="fleet-hero"><span class="fleet-tag">IT OPERATIONS / RECONCILIATION</span>
<strong role="heading" aria-level="1">FleetAudit</strong>
<p>Compare device inventories, triage discrepancies, and see what keeps reaching the help desk.</p>
</div>
""", unsafe_allow_html=True)


def get_inputs(mode):
    if mode == "Demo data":
        sources = {key: (BASE / "data" / f"{key}.csv").read_bytes() for key in SOURCES}
        st.caption("Demo data · All device and ticket records are fictional.")
    else:
        sources = {}
        for col, (key, label) in zip(st.columns(3), SOURCES.items()):
            with col:
                file = st.file_uploader(f"{label} CSV", type="csv", key=key,
                                        help="Optional" if key == "tickets" else "Required")
                if file is not None:
                    sources[key] = file.getvalue()
        if not {"assets", "mdm"} <= sources.keys():
            st.info("Upload both inventory exports to run the audit. Tickets are optional.")
            st.stop()
        st.caption("Upload mode · No demo records are mixed with these files.")
    result = {}
    invalid = False
    for key, data in sources.items():
        try:
            result[key] = read_csv(data, key)
        except InputError as exc:
            st.error(f"{SOURCES[key]}: {exc}")
            invalid = True
    if invalid:
        st.stop()
    return result


mode = st.radio("Data source", ("Demo data", "Upload CSVs"), horizontal=True)
with st.expander("CSV templates and data handling"):
    st.markdown("Use UTF-8 CSVs with the headers shown in the templates. "
                "Limit each file to 5 MiB and 25,000 rows. "
                "Run locally and use only data you're authorized to handle.")
    for col, (key, label) in zip(st.columns(3), SOURCES.items()):
        with col:
            st.download_button(f"{label} template", (BASE / "data" / f"{key}.csv").read_bytes(),
                               f"{key}_example.csv", "text/csv")
    st.caption("The app analyzes exports only. It does not contact MDM services, modify devices, or write uploads to disk.")
inputs = get_inputs(mode)
result = reconcile(inputs["assets"], inputs["mdm"])
findings = list(result.findings)
for col, label, value in zip(
    st.columns(4),
    ("Asset records", "MDM records", "Unique matches", "Findings"),
    (result.assets, result.endpoints, result.matched, len(findings)),
):
    col.metric(label, value, border=True)
st.caption(f"{result.aligned} of {result.matched} uniquely matched devices have no findings. "
           "A single device can generate more than one finding.")

review, tickets, runbook = st.tabs(["Audit findings", "Support trends", "Triage runbook"])
with review:
    st.subheader("Review queue")
    search_col, severity_col, rule_col = st.columns([2, 1, 1])
    search = search_col.text_input("Search findings", placeholder="Serial, issue, or field value", key=f"search-{mode}").strip().casefold()
    severity = severity_col.multiselect("Severity", list(SEVERITY), placeholder="All severities", key=f"severity-{mode}")
    rules = sorted({f.code for f in findings})
    rule = rule_col.selectbox("Rule", ["All rules", *rules], key=f"rule-{mode}")
    shown = [f for f in findings if (not severity or f.severity in severity)
             and (rule == "All rules" or f.code == rule)
             and (not search or search in " ".join(asdict(f).values()).casefold())]
    st.caption(f"Showing {len(shown)} of {len(findings)} findings · High severity first")
    if shown:
        frame = pd.DataFrame([asdict(f) for f in shown])
        st.dataframe(frame, hide_index=True, width="stretch", height=410,
                     column_order=["severity", "serial", "issue", "source", "field", "asset_value", "mdm_value", "code"],
                     column_config={"asset_value": "Asset value", "mdm_value": "MDM value", "code": "Rule code",
                                    "serial": "Serial", "severity": "Severity", "issue": "Finding", "source": "Source", "field": "Field"})
    else:
        st.info("No findings match these filters." if findings else "No findings under the current rules.")
    st.download_button("Download filtered findings", findings_csv(shown), "fleetaudit_findings.csv", "text/csv",
                       disabled=not shown, type="primary", on_click="ignore")

with tickets:
    st.subheader("Support trends")
    if "tickets" not in inputs:
        st.info("Upload a help desk CSV to include support trends.")
    else:
        counts = ticket_counts(inputs["tickets"])
        if not counts:
            st.info("This export contains no tickets.")
        else:
            top, number = counts[0]
            for col, label, value in zip(st.columns(3),
                                         ("Tickets", "Categories", "Most common category"),
                                         (len(inputs["tickets"]), len(counts), f"{top} ({number})")):
                col.metric(label, value, border=True)
            st.caption("Top 10 categories by ticket count. Casing and extra spaces are ignored.")
            table = pd.DataFrame(counts, columns=["Category", "Tickets"])
            st.bar_chart(table.head(10), x="Category", y="Tickets", horizontal=True,
                         sort="-Tickets", color="#62E6BC")
            st.dataframe(table, hide_index=True, width="stretch")
            st.download_button("Download ticket counts", csv_bytes(["category", "count"], counts),
                               "fleetaudit_ticket_counts.csv", "text/csv", on_click="ignore")

with runbook:
    st.subheader("How to triage a finding")
    st.markdown((BASE / "docs" / "RUNBOOK.md").read_text(encoding="utf-8"))
