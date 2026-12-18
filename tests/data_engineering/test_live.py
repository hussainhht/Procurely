"""Full-release tests. Use the dedicated Procurely database only."""

import unittest

from pymongo.errors import OperationFailure

from data_engineering.benchmark import run
from data_engineering.db import LINES, NAME, connect
from data_engineering.load import missing_rows
from data_engineering.pipeline import main
from data_engineering.verify import verify


class Live(unittest.TestCase):
    def setUp(self):
        self.client = connect()
        self.addCleanup(self.client.close)
        self.lines = self.client[NAME][LINES]

    def test_reader(self):
        roles = self.client[NAME].command("connectionStatus")["authInfo"][
            "authenticatedUserRoles"
        ]
        self.assertEqual(roles, [{"role": "read", "db": NAME}])
        self.assertIsNotNone(self.lines.find_one())
        # Impossible predicate prevents mutation even under an incorrect grant.
        with self.assertRaises(OperationFailure) as denied:
            self.lines.update_one(
                {"_id": {"$exists": False}}, {"$set": {"calcard": True}}
            )
        self.assertEqual(denied.exception.code, 13)
        with self.assertRaises(OperationFailure) as denied:
            self.lines.delete_one({"_id": {"$exists": False}})
        self.assertEqual(denied.exception.code, 13)
        with self.assertRaises(OperationFailure) as denied:
            self.lines.insert_one({"_id": self.lines.find_one()["_id"]})
        self.assertEqual(denied.exception.code, 13)

    def test_quality(self):
        flags = {
            "arithmetic_discrepancy": 4073,
            "scientific_po": 657,
            "family_corrected": 28,
            "classification_mismatch": 2,
            "missing_purchase_date": 17436,
            "invalid_purchase_date": 206,
            "unmapped_commodity": 2278,
        }
        counters = {k: {"$sum": {"$cond": ["$data_quality." + k, 1, 0]}} for k in flags}
        row = next(self.lines.aggregate([{"$group": {"_id": None, **counters}}]))
        self.assertEqual(row, {"_id": None, **flags})
        self.assertEqual(
            self.lines.count_documents({"supplier.is_placeholder": True}), 7935
        )
        self.assertEqual(
            self.lines.count_documents(
                {"data_quality.exact_duplicate_group_size": {"$gt": 1}}
            ),
            3386,
        )

    def test_benchmarks(self):
        results = run(self.lines)
        self.assertEqual(len(results), 20)
        self.assertEqual(results["Q01"]["actual"], 16543)
        self.assertEqual(results["Q20"]["actual"], 0)

    def test_reload(self):
        before = self.lines.find_one({"source_row_number": 1})
        self.assertIsNotNone(before)
        main()
        self.assertEqual(self.lines.find_one({"source_row_number": 1}), before)
        self.assertTrue(self.lines.index_information()["source_row_number_1"]["unique"])
        self.assertEqual(verify(self.lines)["rows"], 346018)
        del before["_id"]
        before["po_key"] = "changed"
        with self.assertRaises(RuntimeError):
            missing_rows(self.lines, [before])
