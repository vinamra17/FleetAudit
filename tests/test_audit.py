import unittest
from pathlib import Path

from audit import MAX_BYTES, InputError, findings_csv, read_csv, reconcile, ticket_counts

ROOT = Path(__file__).resolve().parents[1]


def asset(serial, owner="Alex", location="Boston", os="macOS"):
    return {"serial": serial, "owner": owner, "location": location, "os": os}


def device(serial, status="compliant", **kwargs):
    return {**asset(serial, **kwargs), "patch_status": status}


class ReconciliationTests(unittest.TestCase):
    def test_matches_case_and_whitespace_without_dropping_leading_zero(self):
        result = reconcile([asset(" 001a ", "Alex  Kim")], [device("001A", owner="alex kim")])
        self.assertEqual((result.matched, result.aligned, result.findings), (1, 1, ()))
        self.assertEqual(reconcile([asset("001")], [device("1")]).matched, 0)

    def test_duplicate_uses_no_arbitrary_record(self):
        result = reconcile([asset("a"), asset(" A ", owner="Other")], [device("a", "overdue")])
        self.assertEqual(result.matched, 0)
        self.assertEqual([f.code for f in result.findings], ["DUPLICATE_SERIAL"])

    def test_patch_and_field_mismatches(self):
        result = reconcile([asset("a", owner="")], [device("a", "overdue", location="Remote", os="Windows")])
        self.assertEqual(result.matched, 1)
        self.assertEqual(result.aligned, 0)
        self.assertEqual([f.code for f in result.findings], ["PATCH_REVIEW", "LOCATION_MISMATCH", "OS_MISMATCH", "MISSING_FIELD"])

    def test_source_only_and_missing_serial(self):
        result = reconcile([asset("A"), asset("")], [device("B", "")])
        self.assertEqual({f.code for f in result.findings}, {"MISSING_SERIAL", "MISSING_MDM", "MISSING_INVENTORY", "PATCH_REVIEW"})

    def test_demo_expected_findings(self):
        data = {name: read_csv((ROOT / "data" / f"{name}.csv").read_bytes(), name)
                for name in ("assets", "mdm", "tickets")}
        result = reconcile(data["assets"], data["mdm"])
        self.assertEqual((result.assets, result.endpoints, result.matched, result.aligned, len(result.findings)), (13, 11, 9, 5, 10))
        self.assertEqual(ticket_counts(data["tickets"])[0], ("password reset", 6))

    def test_ticket_case_blank_and_tie_break(self):
        self.assertEqual(ticket_counts([{"category": "vpn "}, {"category": "VPN"}, {"category": ""}, {"category": "A"}]),
                         [("vpn", 2), ("a", 1), ("uncategorized", 1)])


class CSVTests(unittest.TestCase):
    def test_bom_case_and_quotes(self):
        rows = read_csv('\ufeff Serial ,Owner ,Location,OS\n001,"Doe, Alex",Boston,macOS\n'.encode(), "assets")
        self.assertEqual((rows[0]["serial"], rows[0]["owner"]), ("001", "Doe, Alex"))

    def test_invalid_inputs(self):
        cases = [(b"", "header"), (b"serial\n001\n", "Missing columns"),
                 (b"category, CATEGORY\nvpn,vpn\n", "unique"), (b"category\nfoo,bar\n", "expected 1"),
                 (b'category\n"vpn', "Invalid CSV"), (b"category\n\xff", "not UTF-8"),
                 (b"category\n\x00", "NUL"), (b"x" * (MAX_BYTES + 1), "5 MiB"),
                 (b"category\n" + b"vpn\n" * 25_001, "25,000")]
        for data, pattern in cases:
            with self.subTest(pattern=pattern), self.assertRaisesRegex(InputError, pattern):
                read_csv(data, "assets" if pattern == "Missing columns" else "tickets")

    def test_empty_export_and_quoted_blank_ticket(self):
        self.assertEqual(read_csv(b"category\n", "tickets"), [])
        self.assertEqual(ticket_counts(read_csv(b'category\n""\n', "tickets")), [("uncategorized", 1)])

    def test_findings_export_escapes_formula_and_empty_has_header(self):
        findings = reconcile([asset("=012")], []).findings
        self.assertIn(b"'=012", findings_csv(findings))
        self.assertTrue(findings_csv([]).startswith(b"severity,code,serial"))
