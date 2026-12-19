"""Cross-format safety and catalogue portability."""

import io
import unittest

import pandas as pd
from openpyxl import load_workbook

from src.ingestion import read_uploaded_dataset
from src.reporting import csv_bytes, workbook_bytes
from src.schema import CLEANING_OPTIONS
from src.workspace import Workspace


class CatalogueExport(unittest.TestCase):
    def test_standalone_excel_retains_identifiers_and_trailing_blank(self):
        df = pd.DataFrame(
            {"product_id": ["00009", None], "price": ["=1+2", None]}, dtype=object
        )
        data = workbook_bytes({"Cleaned Data": df})
        sheet = load_workbook(io.BytesIO(data)).active
        self.assertEqual(sheet["B2"].data_type, "s")
        pd.testing.assert_frame_equal(read_uploaded_dataset(data, "test.xlsx"), df)

    def test_big_combined_report_guard(self):
        with self.assertRaises(ValueError):
            workbook_bytes(
                {"sheet": pd.DataFrame(index=range(10001), columns=range(86))}
            )

    def test_manual_price_revalidation_and_undo(self):
        w = Workspace(pd.DataFrame({"price": ["USD 2"], "currency": ["CAD"]}), "Price")
        self.assertIn("invalid_price_format", w.report["findings"].rule.tolist())
        w.review(1, "price", "Manual", "2")
        self.assertNotIn("invalid_price_format", w.report["findings"].rule.tolist())
        self.assertEqual(w.audit.iloc[0].original_value, "USD 2")
        w.undo()
        self.assertEqual(w.current.price[0], "USD 2")
        self.assertIn("invalid_price_format", w.report["findings"].rule.tolist())

    def test_recleaning_keeps_manual_data_and_audit_order(self):
        data = read_uploaded_dataset(
            b"SKU,name,price\n001, Example ,4.00", "example.csv"
        )
        w = Workspace(data, "Synthetic")
        w.review(1, "product_name", "Manual", "USB-C Gen2")
        rules = dict.fromkeys(CLEANING_OPTIONS, True)
        w.propose(rules)
        w.apply(rules)
        self.assertEqual(w.audit.revision.tolist(), [1, 2])
        self.assertTrue(w.propose(rules).audit.empty)
        exported = read_uploaded_dataset(csv_bytes(w.current), "catalogue.csv")
        self.assertEqual(exported.product_name[0], "USB-C Gen2")
        self.assertEqual(exported.product_id[0], "001")
