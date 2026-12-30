import contextlib
import io
import json
import os
import shutil
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from notes2routing.__main__ import main
from notes2routing.check import check, good_products
from notes2routing.db import load
from notes2routing.mrp import plan, workdays_before
from notes2routing.sap import routing_payloads

DATA = Path(__file__).resolve().parent.parent / "data"


class PipelineTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)
        self.data = self.temp / "data"
        shutil.copytree(DATA, self.data)

    def load(self):
        db = load(self.data)
        self.addCleanup(db.close)
        check(db)
        return db

    def problems(self, db, product):
        query = "SELECT message FROM problem WHERE product_id = ?"
        return [message for (message,) in db.execute(query, (product,))]

    def note(self, product, text):
        (self.data / "notes" / f"{product}.txt").write_text(text, encoding="utf-8")

    def run_command(self, *extra):
        with contextlib.redirect_stdout(io.StringIO()):
            main(["--data", str(self.data), "--out", str(self.temp / "out"), *extra])

    def test_only_clean_plans_pass(self):
        db = self.load()
        self.assertEqual([p for p, _ in good_products(db)], ["TUBE-15-SOFT", "TUBE-22-HARD"])
        messages = "\n".join(self.problems(db, "TUBE-28-SOFT"))
        self.assertIn("unknown machine", messages)
        self.assertIn("missing step: Annealing furnace", messages)
        self.assertIn("line 4: no time per piece", messages)

    def test_wrong_order_is_found(self):
        self.note("TUBE-22-HARD", "saw 1 min setup 1 s/pc\npress 1 min setup 1 s/pc\ndraw 1 min setup 1 s/pc")
        messages = self.problems(self.load(), "TUBE-22-HARD")
        self.assertIn("wrong order: Extrusion press must come before Saw", messages)

    def test_missing_note_is_found(self):
        (self.data / "notes" / "TUBE-22-HARD.txt").unlink()
        self.assertIn("no steps found", self.problems(self.load(), "TUBE-22-HARD"))

    def test_sap_payload(self):
        payloads = routing_payloads(self.load())
        self.assertEqual(len(payloads), 2)
        operations = payloads[0]["to_Sequence"][0]["to_Operation"]
        self.assertEqual([o["Operation"] for o in operations], ["0010", "0020", "0030", "0040"])
        self.assertEqual(operations[2]["StandardWorkQuantity1"], "60")
        self.assertEqual(operations[2]["StandardWorkQuantity2"], "0.667")

    def test_plan_uses_stock_and_blocks_bad_plans(self):
        make, buy, blocked = plan(self.load())
        self.assertEqual([(m.product, m.qty) for m in make], [("TUBE-15-SOFT", 560), ("TUBE-22-HARD", 400)])
        self.assertEqual([b.qty for b in buy], [155.2, 704])
        self.assertEqual([(p, q) for p, q, _ in blocked], [("TUBE-28-SOFT", 200)])

    def test_workdays_skip_weekends(self):
        self.assertEqual(workdays_before(date(2027, 1, 18), 1), date(2027, 1, 15))

    def test_command_writes_files(self):
        self.run_command()
        self.run_command()
        routings = (self.temp / "out" / "routings.json").read_text(encoding="utf-8")
        self.assertEqual(len(json.loads(routings)), 2)
        self.assertIn("## Buy", (self.temp / "out" / "report.md").read_text(encoding="utf-8"))

    def test_send_needs_a_sign_in(self):
        with mock.patch.dict(os.environ, clear=True), self.assertRaises(SystemExit) as caught:
            self.run_command("--send")
        self.assertIn("SAP_PASSWORD", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
