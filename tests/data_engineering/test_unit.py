import csv
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from data_engineering.extract import COLUMNS, annotated, metadata, records
from data_engineering.transform import date, money, periods, point, transform
from data_engineering.verify import compare


def fixture(**changes):
    row = dict.fromkeys(COLUMNS, "")
    row.update(
        {
            "Creation Date": "07/01/2013",
            "Fiscal Year": "2013-2014",
            "Department Name": "State",
            "Purchase Order Number": "0001",
            "Acquisition Type": "IT Goods",
            "Acquisition Method": "CMAS",
            "CalCard": "NO",
            "Item Name": "  usb\n  cable ",
            "Supplier Code": "001",
            "Supplier Name": " a  b ",
            "Supplier Qualifications": "CA-SB CA-MB CA-SB",
            "Supplier Zip Code": "1760",
            "Location": "1760\n(42.1, -71.1)",
            "Quantity": "3",
            "Unit Price": "$2756.67",
            "Total Price": "$8270.00",
        }
    )
    row.update(changes)
    return row


class Unit(unittest.TestCase):
    def test_extraction(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "fixture.csv"
            with path.open("w", encoding="utf8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=COLUMNS)
                w.writeheader()
                w.writerows(
                    [fixture(), fixture(**{"Item Name": 'café,\n"test"'}), fixture()]
                )
            rows = list(annotated(path))
            self.assertEqual(
                [(n, size, dup) for n, _, size, dup in rows],
                [(1, 2, False), (2, 1, False), (3, 2, True)],
            )
            self.assertEqual(rows[1][1]["Item Name"], 'café,\n"test"')
            self.assertEqual(rows[0][1], fixture())
            with self.assertRaises(ValueError):
                metadata(path)
            for content in ["bad,header", ",".join(COLUMNS) + "\nshort"]:
                path.write_text(content)
                with self.assertRaises(ValueError):
                    list(records(path))

    def test_dates(self):
        self.assertIsNone(date("02/29/2013"))
        self.assertIsNone(date("2/02/2013"))
        for month, quarter in [(1, 3), (4, 4), (6, 4), (7, 1), (10, 2)]:
            p = periods(date(f"{month:02}/01/2013"))
            self.assertEqual(p["fiscal_quarter_num"], quarter)
            self.assertEqual(
                p["fiscal_year"], "2012-2013" if month < 7 else "2013-2014"
            )
        for value, status in [
            ("", "missing"),
            ("02/30/2013", "invalid_format"),
            ("01/01/6070", "out_of_range_typo"),
            ("02/29/2012", "valid"),
        ]:
            d = transform(1, fixture(**{"Purchase Date": value}))
            self.assertEqual(d["purchase_date_status"], status)
            self.assertEqual(d["purchase_date_raw"], value or None)
            self.assertEqual(bool(d["purchase_date"]), status == "valid")

    def test_enrichment(self):
        d = transform(2, fixture(**{"LPA Number": "007"}))
        self.assertEqual(d["po_key"], "State||0001")
        self.assertTrue(d["is_contract_spend"])
        self.assertEqual(d["calendar_quarter"], "2013-Q3")
        self.assertEqual(d["creation_year_month"], "2013-07")
        self.assertEqual(d["item"]["name_normalized"], "USB CABLE")
        s = d["supplier"]
        self.assertEqual(s["name_normalized"], "A B")
        self.assertEqual(s["qualifications"], ["CA-MB", "CA-SB"])
        self.assertEqual(s["zip_code_5"], "01760")
        self.assertEqual(s["location"]["coordinates"], [-71.1, 42.1])
        self.assertIsNone(point("(91, 45)"))

    def test_money(self):
        self.assertEqual(money("$-0.01"), Decimal("-.01"))
        for v in ["$12", "$NaN", "12.34", "$1.234"]:
            with self.assertRaises(ValueError):
                money(v)
        d = transform(1, fixture())
        self.assertFalse(d["data_quality"]["arithmetic_discrepancy"])
        self.assertEqual(d["total_price"].to_decimal(), Decimal("8270.00"))
        d = transform(1, fixture(**{"Total Price": "$-0.01"}))
        self.assertTrue(d["is_negative_adjustment"])
        self.assertTrue(d["data_quality"]["arithmetic_discrepancy"])

    def test_missing(self):
        d = transform(
            1,
            fixture(
                **{"Total Price": "", "Supplier Code": "0", "Supplier Name": "Unknown"}
            ),
        )
        self.assertIsNone(d["total_price"])
        self.assertTrue(d["data_quality"]["has_missing_item_price"])
        self.assertFalse(d["is_zero_dollar"])
        self.assertTrue(d["supplier"]["is_placeholder"])

    def test_classification(self):
        d = transform(
            1,
            fixture(
                **{
                    "Purchase Order Number": "8.26e+014",
                    "Family": "3018000",
                    "Classification Codes": "301817\n31161801",
                    "Normalized UNSPSC": "3018173",
                }
            ),
        )
        self.assertTrue(d["data_quality"]["is_po_number_corrupted"])
        self.assertEqual(d["unspsc"]["family_code"], "30180000")
        self.assertTrue(d["data_quality"]["classification_mismatch"])

    def test_fail_closed(self):
        for k, v in [
            ("Quantity", "0"),
            ("Fiscal Year", "2011-2012"),
            ("CalCard", "maybe"),
            ("Department Name", ""),
            ("Supplier Code", "x"),
            ("Creation Date", "bad"),
        ]:
            with self.assertRaises(ValueError):
                transform(1, fixture(**{k: v}))
        with self.assertRaises(RuntimeError):
            compare({"net": Decimal("1.01")}, {"net": Decimal("1.00")})
