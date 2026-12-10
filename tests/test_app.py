import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "app.py")


class DashboardTests(unittest.TestCase):
    def test_demo_and_search(self):
        app = AppTest.from_file(APP).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[3].value, "10")
        app.text_input[0].set_value("A002").run()
        self.assertFalse(app.exception)
        self.assertEqual(set(app.dataframe[0].value["serial"]), {"A002"})
        app.text_input[0].set_value("not-found").run()
        self.assertIn("No findings match these filters.", [x.value for x in app.info])

    def test_upload_waits_for_both_files(self):
        app = AppTest.from_file(APP).run()
        app.radio[0].set_value("Upload CSVs").run()
        self.assertFalse(app.exception)
        self.assertFalse(app.metric)
        self.assertIn("Upload both inventory exports to run the audit.", app.info[0].value)

    def test_authorized_upload_and_invalid_optional_file(self):
        app = AppTest.from_file(APP).run()
        app.radio[0].set_value("Upload CSVs").run()
        app.file_uploader[0].upload("assets.csv", b"serial,owner,location,os\n0001,Kim,Boston,macOS\n")
        app.file_uploader[1].upload("mdm.csv", b"serial,owner,location,os,patch_status\n0001,Riley,Boston,macOS,compliant\n")
        app.run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[0].value, "1")
        self.assertEqual(list(app.dataframe[0].value["serial"]), ["0001"])
        self.assertEqual(list(app.dataframe[0].value["code"]), ["OWNER_MISMATCH"])
        app.file_uploader[2].upload("not-tickets.csv", b"bad_header\nexample\n").run()
        self.assertFalse(app.metric)
        self.assertEqual(app.error[0].value, "Help desk tickets: Missing columns: category.")
