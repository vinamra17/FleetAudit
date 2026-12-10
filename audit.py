"""FleetAudit's reconciliation logic. No web, device, or vendor dependencies."""
import csv
import io
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, fields

REQUIRED = {
    "assets": ("serial", "owner", "location", "os"),
    "mdm": ("serial", "owner", "location", "os", "patch_status"),
    "tickets": ("category",),
}
MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 25_000
SEVERITY = {"High": 0, "Medium": 1, "Low": 2}
COMPLIANT = {"compliant", "up to date", "up-to-date", "patched"}
NONCOMPLIANT = {"noncompliant", "non-compliant", "outdated", "overdue", "unpatched"}
Row = dict[str, str]


class InputError(ValueError):
    """CSV validation error suitable for explaining to the operator."""


@dataclass(frozen=True)
class Finding:
    severity: str
    code: str
    serial: str
    issue: str
    source: str
    field: str = ""
    asset_value: str = ""
    mdm_value: str = ""


@dataclass(frozen=True)
class AuditResult:
    assets: int
    endpoints: int
    matched: int
    aligned: int
    findings: tuple[Finding, ...]


def read_csv(data: bytes, source: str) -> list[Row]:
    """Validate a bounded UTF-8 CSV, retaining identifier strings and row numbers."""
    if len(data) > MAX_BYTES:
        raise InputError("File exceeds 5 MiB.")
    try:
        content = data.decode("utf-8-sig")
        if "\x00" in content:
            raise InputError("File contains a NUL character; export it as UTF-8 CSV.")
        reader = csv.reader(io.StringIO(content, newline=""), strict=True)
        header = [column.strip().casefold() for column in next(reader, [])]
        if not header:
            raise InputError("CSV header is missing.")
        if not all(header) or len(set(header)) != len(header):
            raise InputError("CSV headers must be nonempty and unique.")
        missing = set(REQUIRED[source]) - set(header)
        if missing:
            raise InputError("Missing columns: " + ", ".join(sorted(missing)) + ".")
        rows = []
        for values in reader:
            if not values:
                continue
            if len(values) != len(header):
                raise InputError(f"CSV line {reader.line_num} has {len(values)} values; expected {len(header)}.")
            if len(rows) >= MAX_ROWS:
                raise InputError("CSV exceeds 25,000 data rows.")
            row = dict(zip(header, (value.strip() for value in values)))
            row["_line"] = str(reader.line_num)
            rows.append(row)
        return rows
    except UnicodeDecodeError as exc:
        raise InputError("File is not UTF-8. Re-export as UTF-8 CSV.") from exc
    except csv.Error as exc:
        raise InputError("Invalid CSV structure. Check quotes and field lengths.") from exc


def normalized(value: str) -> str:
    """Ignore casing and repeated internal whitespace when comparing text fields."""
    return " ".join(value.split()).casefold()


def group_devices(rows: list[Row], source: str, findings: list[Finding]) -> dict[str, list[Row]]:
    groups = defaultdict(list)
    for number, row in enumerate(rows, start=2):
        serial = row["serial"].strip().upper()
        if not serial:
            findings.append(Finding("High", "MISSING_SERIAL", "", f"Missing serial at CSV line {row.get('_line', number)}", source, "serial"))
            continue
        groups[serial].append(row)
    for serial, group in groups.items():
        if len(group) > 1:
            details = f"{len(group)} records share this serial; comparison skipped"
            findings.append(Finding("High", "DUPLICATE_SERIAL", serial, details, source, "serial"))
    return groups


def reconcile(assets: list[Row], endpoints: list[Row]) -> AuditResult:
    """Match only unambiguous serials; never choose a winner among duplicates."""
    findings = []
    a = group_devices(assets, "Asset inventory", findings)
    b = group_devices(endpoints, "MDM", findings)
    matched = aligned = 0
    for serial in sorted(a.keys() | b.keys()):
        asset_rows, mdm_rows = a.get(serial, []), b.get(serial, [])
        if not asset_rows:
            findings.append(Finding("Medium", "MISSING_INVENTORY", serial, "Present in MDM only", "MDM"))
        if not mdm_rows:
            findings.append(Finding("High", "MISSING_MDM", serial, "Present in asset inventory only", "Asset inventory"))
        if len(asset_rows) > 1 or len(mdm_rows) > 1:
            continue
        before = len(findings)
        if asset_rows and mdm_rows:
            matched += 1
            asset, mdm = asset_rows[0], mdm_rows[0]
            for field in ("owner", "location", "os"):
                left, right = asset[field], mdm[field]
                if not left or not right:
                    findings.append(Finding("Low", "MISSING_FIELD", serial, f"Missing {field} value", "Both exports", field, left, right))
                elif normalized(left) != normalized(right):
                    findings.append(Finding("Medium", f"{field.upper()}_MISMATCH", serial, f"{field.capitalize()} mismatch", "Both exports", field, left, right))
        if mdm_rows:
            status = mdm_rows[0]["patch_status"]
            if normalized(status) not in COMPLIANT:
                severity = "High" if normalized(status) in NONCOMPLIANT else "Medium"
                findings.append(Finding(severity, "PATCH_REVIEW", serial, "Review reported patch status", "MDM", "patch_status", mdm_value=status))
        if asset_rows and mdm_rows and len(findings) == before:
            aligned += 1
    findings.sort(key=lambda f: (SEVERITY[f.severity], f.serial, f.code, f.source, f.issue))
    return AuditResult(len(assets), len(endpoints), matched, aligned, tuple(findings))


def ticket_counts(rows: list[Row]) -> list[tuple[str, int]]:
    counts = Counter(normalized(row["category"]) or "uncategorized" for row in rows)
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))


def csv_bytes(headers: list[str], rows) -> bytes:
    """Write a UTF-8 CSV and neutralize spreadsheet formula prefixes in values."""
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(headers)
    for row in rows:
        safe = []
        for value in row:
            test = value.lstrip() if isinstance(value, str) else ""
            if isinstance(value, str) and (test.startswith(("=", "+", "-", "@", "＝", "＋", "－", "＠")) or value.startswith(("\t", "\r", "\n"))):
                value = "'" + value
            safe.append(value)
        writer.writerow(safe)
    return output.getvalue().encode("utf-8")


def findings_csv(findings) -> bytes:
    return csv_bytes([f.name for f in fields(Finding)], (asdict(f).values() for f in findings))
