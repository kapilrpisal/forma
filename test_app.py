"""
Forma — Automated Tests

Run from the directory containing app.py and test_app.py:

    python -m unittest test_app -v

These tests use the actual functions defined in app.py.
No core processing logic is mocked.

Note: app.py contains top-level Streamlit UI code, so importing
it directly may produce Streamlit bare-mode warnings. These
warnings do not necessarily indicate test failures.

Tests have not been executed in the target environment.
"""

import unittest

import pandas as pd

from app import (
    CLEANING_OPTIONS,
    DIMENSIONS,
    REQUIRED_FIELDS,
    generate_demo_catalogue,
    assess_quality,
    clean_dataset,
    compare_assessments,
    spreadsheet_safe_value,
    spreadsheet_safe_frame,
    csv_bytes,
)


class TestForma(unittest.TestCase):

    def setUp(self):
        self.catalogue = pd.DataFrame([
            {
                "product_id": "PRD-001",
                "product_name": "  Wireless Mouse  ",
                "category": "electronics",
                "brand": "Northline",
                "price": "CAD 49.99",
                "currency": "cad",
                "quantity": "10",
                "weight": 500,
                "unit": "g",
                "supplier": "Aster Distribution",
                "stock_status": "available",
            },
            {
                "product_id": "PRD-002",
                "product_name": "Notebook",
                "category": "Office Supplies",
                "brand": "Oakwell",
                "price": -15.0,
                "currency": "CAD",
                "quantity": -3,
                "weight": 1.0,
                "unit": "unknown",
                "supplier": "Summit Commerce",
                "stock_status": "In Stock",
            },
            {
                "product_id": "PRD-003",
                "product_name": "N/A",
                "category": "Unknown Category",
                "brand": "Veyra",
                "price": "EUR 49.99",
                "currency": "CAD",
                "quantity": 2.5,
                "weight": 2.0,
                "unit": "kg",
                "supplier": None,
                "stock_status": "Pending Confirmation",
            },
        ], dtype=object)

        self.options = {
            key: True for key in CLEANING_OPTIONS
        }

    # --------------------------------------------------------
    # Synthetic data
    # --------------------------------------------------------

    def test_deterministic_synthetic_data(self):
        first = generate_demo_catalogue(rows=200, seed=42)
        second = generate_demo_catalogue(rows=200, seed=42)
        different = generate_demo_catalogue(rows=200, seed=43)

        pd.testing.assert_frame_equal(first, second)

        self.assertFalse(first.equals(different))

        # Generator appends 2.5% exact duplicate records.
        self.assertEqual(len(first), 205)

        self.assertTrue(
            set(REQUIRED_FIELDS).issubset(first.columns)
        )

    # --------------------------------------------------------
    # Validation and scoring
    # --------------------------------------------------------

    def test_missing_value_findings(self):
        result = assess_quality(self.catalogue)

        missing = result["findings"][
            result["findings"]["rule"] == "missing_value"
        ]

        self.assertEqual(result["missing_values"], 2)
        self.assertEqual(len(missing), 2)

        self.assertEqual(
            set(missing["column"]),
            {"product_name", "supplier"},
        )

        self.assertLess(
            result["scores"]["Completeness"],
            100,
        )

    def test_duplicate_findings(self):
        df = pd.concat(
            [self.catalogue, self.catalogue.iloc[[0]]],
            ignore_index=True,
        )

        result = assess_quality(df)

        findings = result["findings"]

        duplicate_rows = findings[
            findings["rule"] == "duplicate_row"
        ]

        duplicate_ids = findings[
            findings["rule"] == "duplicate_product_id"
        ]

        # Both members of each duplicate group are flagged.
        self.assertEqual(result["duplicate_rows"], 2)
        self.assertEqual(result["duplicate_ids"], 2)

        self.assertEqual(len(duplicate_rows), 2)
        self.assertEqual(len(duplicate_ids), 2)

        self.assertEqual(
            set(duplicate_rows["row"]),
            {1, 4},
        )

        self.assertLess(
            result["scores"]["Uniqueness"],
            100,
        )

    def test_invalid_value_findings(self):
        result = assess_quality(self.catalogue)
        rules = set(result["findings"]["rule"])

        expected = {
            "negative_price",
            "invalid_quantity",
            "invalid_price_format",
            "unsupported_weight_unit",
            "unknown_category",
            "unknown_stock_status",
        }

        self.assertTrue(expected.issubset(rules))

    def test_score_boundaries_and_calculation(self):
        result = assess_quality(self.catalogue)

        available_scores = []

        for dimension in DIMENSIONS:
            score = result["scores"][dimension]
            checks = result["opportunities"][dimension]
            failures = result["failures"][dimension]

            self.assertGreaterEqual(failures, 0)
            self.assertLessEqual(failures, checks)

            if checks == 0:
                self.assertIsNone(score)
            else:
                self.assertGreaterEqual(score, 0)
                self.assertLessEqual(score, 100)

                expected = 100 * (1 - failures / checks)

                self.assertAlmostEqual(score, expected)
                available_scores.append(score)

        # All four configured dimensions have equal weights.
        expected_overall = (
            sum(available_scores) / len(available_scores)
        )

        self.assertAlmostEqual(
            result["overall"],
            expected_overall,
        )

    # --------------------------------------------------------
    # Conservative cleaning
    # --------------------------------------------------------

    def test_cleaning_corrects_recoverable_values(self):
        cleaned, audit = clean_dataset(
            self.catalogue,
            self.options,
        )

        self.assertEqual(
            cleaned.at[0, "product_name"],
            "Wireless Mouse",
        )

        self.assertEqual(
            cleaned.at[0, "category"],
            "Electronics",
        )

        self.assertEqual(cleaned.at[0, "currency"], "CAD")
        self.assertAlmostEqual(cleaned.at[0, "price"], 49.99)
        self.assertEqual(cleaned.at[0, "quantity"], 10)
        self.assertAlmostEqual(cleaned.at[0, "weight"], 0.5)
        self.assertEqual(cleaned.at[0, "unit"], "kg")

        self.assertEqual(
            cleaned.at[0, "stock_status"],
            "In Stock",
        )

        self.assertTrue(
            pd.isna(cleaned.at[2, "product_name"])
        )

        self.assertFalse(audit.empty)

    def test_cleaning_preserves_original_and_unresolved_values(self):
        snapshot = self.catalogue.copy(deep=True)

        cleaned, audit = clean_dataset(
            self.catalogue,
            self.options,
        )

        # The input DataFrame must remain unchanged.
        pd.testing.assert_frame_equal(
            self.catalogue,
            snapshot,
        )

        self.assertEqual(len(cleaned), len(snapshot))

        self.assertEqual(
            list(cleaned.columns),
            list(snapshot.columns),
        )

        # Invalid or ambiguous values must not be invented,
        # deleted or silently corrected.
        unresolved = [
            (1, "price"),
            (1, "quantity"),
            (1, "weight"),
            (1, "unit"),
            (2, "category"),
            (2, "price"),
            (2, "currency"),
            (2, "quantity"),
            (2, "stock_status"),
        ]

        for row, column in unresolved:
            with self.subTest(row=row, column=column):
                self.assertEqual(
                    cleaned.at[row, column],
                    snapshot.at[row, column],
                )

        self.assertTrue(
            pd.isna(cleaned.at[2, "supplier"])
        )

    def test_cleaning_preserves_duplicate_records(self):
        df = pd.concat(
            [self.catalogue, self.catalogue.iloc[[0]]],
            ignore_index=True,
        )

        cleaned, audit = clean_dataset(df, self.options)

        self.assertEqual(len(cleaned), len(df))

        result = assess_quality(cleaned)

        self.assertEqual(result["duplicate_rows"], 2)
        self.assertEqual(result["duplicate_ids"], 2)

    def test_audit_log_accuracy(self):
        cleaned, audit = clean_dataset(
            self.catalogue,
            self.options,
        )

        self.assertFalse(audit.empty)

        self.assertEqual(
            list(audit.columns),
            [
                "row",
                "product_id",
                "column",
                "original_value",
                "corrected_value",
                "operation",
            ],
        )

        price_audit = audit[
            (audit["row"] == 1)
            & (audit["column"] == "price")
        ]

        self.assertEqual(len(price_audit), 1)

        entry = price_audit.iloc[0]

        self.assertEqual(entry["product_id"], "PRD-001")
        self.assertEqual(entry["original_value"], "CAD 49.99")
        self.assertEqual(entry["corrected_value"], "49.99")
        self.assertEqual(entry["operation"], "Parse valid price")

        # Audit rows use one-based source record numbers.
        self.assertTrue(audit["row"].between(1, len(cleaned)).all())

    def test_disabled_cleaning_options(self):
        disabled = {
            key: False for key in CLEANING_OPTIONS
        }

        cleaned, audit = clean_dataset(
            self.catalogue,
            disabled,
        )

        pd.testing.assert_frame_equal(
            cleaned,
            self.catalogue,
        )

        self.assertTrue(audit.empty)

    def test_repeated_cleaning_is_idempotent(self):
        first, first_audit = clean_dataset(
            self.catalogue,
            self.options,
        )

        second, second_audit = clean_dataset(
            first,
            self.options,
        )

        pd.testing.assert_frame_equal(first, second)

        self.assertFalse(first_audit.empty)
        self.assertTrue(second_audit.empty)

    def test_before_after_comparison(self):
        before = assess_quality(self.catalogue)

        cleaned, audit = clean_dataset(
            self.catalogue,
            self.options,
        )

        after = assess_quality(cleaned)

        comparison = compare_assessments(before, after)

        self.assertGreater(comparison["resolved"], 0)
        self.assertGreater(after["overall"], before["overall"])

        self.assertEqual(before["rows"], after["rows"])

        self.assertEqual(
            before["missing_values"],
            after["missing_values"],
        )

        self.assertEqual(
            before["issue_count"],
            comparison["resolved"] + comparison["persistent"],
        )

        self.assertEqual(
            after["issue_count"],
            comparison["new"] + comparison["persistent"],
        )

    # --------------------------------------------------------
    # Empty and unexpected datasets
    # --------------------------------------------------------

    def test_empty_dataset(self):
        empty = pd.DataFrame(columns=REQUIRED_FIELDS)

        result = assess_quality(empty)

        self.assertEqual(result["rows"], 0)
        self.assertEqual(result["missing_values"], 0)
        self.assertIsNone(result["overall"])

        for dimension in DIMENSIONS:
            self.assertIsNone(result["scores"][dimension])

        cleaned, audit = clean_dataset(empty, self.options)

        self.assertTrue(cleaned.empty)
        self.assertTrue(audit.empty)

        self.assertEqual(
            list(cleaned.columns),
            list(empty.columns),
        )

    def test_missing_required_columns(self):
        df = pd.DataFrame({
            "product_id": ["PRD-001"],
            "price": [25.0],
        })

        result = assess_quality(df)

        expected_missing = (
            set(REQUIRED_FIELDS) - set(df.columns)
        )

        self.assertEqual(
            set(result["missing_required"]),
            expected_missing,
        )

        schema_findings = result["findings"][
            result["findings"]["rule"]
            == "missing_required_column"
        ]

        self.assertEqual(
            len(schema_findings),
            len(expected_missing),
        )

        self.assertLess(
            result["scores"]["Completeness"],
            100,
        )

        cleaned, audit = clean_dataset(df, self.options)

        self.assertEqual(list(cleaned.columns), list(df.columns))
        self.assertEqual(len(cleaned), len(df))

    def test_unexpected_columns(self):
        df = pd.DataFrame({
            "custom_field": ["  example  ", "N/A"],
        })

        result = assess_quality(df)

        self.assertEqual(result["recognized_columns"], [])
        self.assertIsNone(result["scores"]["Validity"])

        cleaned, audit = clean_dataset(df, self.options)

        self.assertEqual(
            list(cleaned.columns),
            ["custom_field"],
        )

        self.assertEqual(cleaned.at[0, "custom_field"], "example")

        self.assertTrue(
            pd.isna(cleaned.at[1, "custom_field"])
        )

    # --------------------------------------------------------
    # Spreadsheet export security
    # --------------------------------------------------------

    def test_spreadsheet_formula_escaping(self):
        dangerous_values = [
            "=1+1",
            "+SUM(A1:A2)",
            "-2+3",
            "@SUM(A1:A2)",
            "  =1+1",
            "\t=1+1",
            "\r=1+1",
            "\n=1+1",
        ]

        for value in dangerous_values:
            with self.subTest(value=repr(value)):
                self.assertEqual(
                    spreadsheet_safe_value(value),
                    "'" + value,
                )

        safe_values = [
            "Wireless Mouse",
            "PRD-001",
            "CAD",
            49.99,
            -15,
            0,
            None,
        ]

        for value in safe_values:
            with self.subTest(value=value):
                self.assertEqual(
                    spreadsheet_safe_value(value),
                    value,
                )

    def test_spreadsheet_safe_frame_preserves_original(self):
        df = pd.DataFrame({
            "=unsafe_header": ["=1+1", "Normal text"],
            "price": [-15.0, 49.99],
        })

        snapshot = df.copy(deep=True)

        safe = spreadsheet_safe_frame(df)

        self.assertIn("'=unsafe_header", safe.columns)

        self.assertEqual(
            safe.at[0, "'=unsafe_header"],
            "'=1+1",
        )

        self.assertEqual(
            safe.at[1, "'=unsafe_header"],
            "Normal text",
        )

        self.assertEqual(safe.at[0, "price"], -15.0)

        pd.testing.assert_frame_equal(df, snapshot)

    def test_csv_export_formula_escaping(self):
        df = pd.DataFrame({
            "product_name": ["=1+1", "Notebook"],
            "price": [-15, 25],
        })

        exported = csv_bytes(df)

        self.assertIsInstance(exported, bytes)

        text = exported.decode("utf-8-sig")

        self.assertIn("'=1+1", text)
        self.assertIn("Notebook", text)
        self.assertIn("-15", text)

        self.assertEqual(df.at[0, "product_name"], "=1+1")


if __name__ == "__main__":
    unittest.main(verbosity=2)