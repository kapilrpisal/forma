"""End-to-end checks on real CSV bytes, workbooks and synthetic catalogues."""

import io
import unittest
from zipfile import ZipFile

import numpy as np
import pandas as pd
from openpyxl import Workbook, load_workbook

from src.cleaning import clean_dataset
from src.demo import generate_demo_catalogue
from src.ingestion import (
    UploadError,
    map_columns,
    read_uploaded_dataset,
    suggested_mapping,
    worksheets,
)
from src.reporting import create_excel_workbook, csv_bytes, spreadsheet_safe_value
from src.schema import CLEANING_OPTIONS, MAX_ROWS, MAX_UPLOAD_MB
from src.scoring import calculate_scores, compare_assessments
from src.validation import assess_quality
from src.values import is_missing, parse_number, parse_price
from src.workspace import Workspace

ALL = dict.fromkeys(CLEANING_OPTIONS, True)


def workbook_bytes(w):
    return create_excel_workbook(
        w.raw,
        w.original,
        w.current,
        w.before,
        w.report,
        w.audit,
        w.mapping,
        compare_assessments(w.before, w.report),
        w.modified,
    )


def sample():
    return pd.DataFrame(
        {
            "product_id": ["001", "aBc-02"],
            "product_name": [" USB-C ", "Café"],
            "price": ["CAD 1,234.50", "-10"],
            "currency": ["cad", "CAD"],
            "category": ["tech", "Office"],
            "quantity": ["1", 2],
            "weight": [1, 5],
            "unit": ["lb", "mg"],
        },
        dtype=object,
    )


class Inputs(unittest.TestCase):
    def test_mapping_collisions_and_unicode(self):
        df = pd.DataFrame(
            {"SKU": ["001"], "Item Code": ["A"], "名前": ["紙"], "cost": ["2"]}
        )
        self.assertEqual(suggested_mapping(df), {"product_id": "SKU", "price": "cost"})
        mapped = map_columns(df, {"product_id": "Item Code", "product_name": "名前"})
        self.assertEqual(
            mapped.columns.tolist(), ["SKU", "product_id", "product_name", "cost"]
        )
        self.assertEqual(mapped.iloc[0].tolist(), df.iloc[0].tolist())
        with self.assertRaises(UploadError):
            map_columns(df, {"product_id": "SKU", "brand": "SKU"})

    def test_mapping_overrides_canonical_name(self):
        df = pd.DataFrame({"product_id": ["wrong"], "SKU": ["right"]})
        mapped = map_columns(df, {"product_id": "SKU"})
        self.assertEqual(mapped.at[0, "product_id"], "right")
        self.assertEqual(mapped.at[0, "product_id__2"], "wrong")

    def test_bad_files(self):
        for data in [
            b"",
            b"a,b\n",
            b",b\n1,2",
            b"a,a\n1,2",
            b'a\n"open',
            b"a,b\n1",
            b"a\n1,2",
            b"a\n\x00",
            b"a\n" + b"x" * 1025,
            b"a" * (MAX_UPLOAD_MB * 1024**2 + 1),
        ]:
            with self.assertRaises(UploadError):
                read_uploaded_dataset(data, "x.csv")
        for extension in ["xlsx", "xls", "txt"]:
            with self.assertRaises(UploadError):
                read_uploaded_dataset(b"invalid", "data." + extension)

    def test_capacity_guards(self):
        for data in [
            b"x\n" + b"1\n" * (MAX_ROWS + 1),
            (",".join(map(str, range(51))) + "\n1").encode(),
        ]:
            with self.assertRaises(UploadError):
                read_uploaded_dataset(data, "x.csv")
        output = io.BytesIO()
        with ZipFile(output, "w") as z:
            for i in range(301):
                z.writestr(str(i), "")
        with self.assertRaises(UploadError):
            worksheets(output.getvalue())

    def test_legacy_workbook_and_sheet_selection(self):
        book = Workbook()
        book.active.title = "Summary"
        book.active.append(["Status"])
        book.active.append(["OK"])
        ws = book.create_sheet("Cleaned Data")
        ws.append(["SKU", "name"])
        ws.append(["0001", "Crème"])
        unsafe = book.create_sheet("Formulas")
        unsafe.append(["cost"])
        unsafe.append(["=1+1"])
        output = io.BytesIO()
        book.save(output)
        data = output.getvalue()
        self.assertEqual(worksheets(data), ["Summary", "Cleaned Data", "Formulas"])
        self.assertEqual(read_uploaded_dataset(data, "x.xlsx").at[0, "SKU"], "0001")
        self.assertEqual(
            read_uploaded_dataset(data, "x.xlsx", "Summary").at[0, "Status"], "OK"
        )
        for sheet in ["Missing", "Formulas"]:
            with self.assertRaises(UploadError):
                read_uploaded_dataset(data, "x.xlsx", sheet)

    def test_csv_special_characters(self):
        df = pd.DataFrame(
            {"SKU": ["00012", "002"], "名前": ['茶,\r\n"青"', "français"]}, dtype=object
        )
        pd.testing.assert_frame_equal(
            read_uploaded_dataset(csv_bytes(df), "input.CSV"), df
        )

    def test_csv_injection_and_header_collision(self):
        for value in ["\ufeff =1", "＋cmd", "@A1", "\tHello", "\r-2+3", "  =2"]:
            self.assertEqual(spreadsheet_safe_value(value), "'" + value)
        df = pd.DataFrame({"=A": ["=1"], "'=A": ["-1+2"]})
        out = read_uploaded_dataset(csv_bytes(df), "x.csv")
        self.assertEqual(len(set(out.columns)), 2)
        self.assertEqual(out.iloc[0].tolist(), ["'=1", "'-1+2"])

    def test_excel_literal_text_no_formulas_or_hyperlinks(self):
        df = pd.DataFrame(
            {
                "=A": ["=1+2", "@A", "https://example.org", "{=123}"],
                "SKU": ["0001", "002", "003", "004"],
            }
        )
        data = workbook_bytes(Workspace(df, "Example"))
        wb = load_workbook(io.BytesIO(data))
        self.assertEqual(wb.sheetnames[0], "Cleaned Data")
        for ws in wb:
            for row in ws:
                for cell in row:
                    self.assertNotEqual(cell.data_type, "f")
                    self.assertIsNone(cell.hyperlink)
        self.assertEqual(
            read_uploaded_dataset(data, "x.xlsx")["=A"].tolist(), df["=A"].tolist()
        )


class Rules(unittest.TestCase):
    def test_tokens_and_nonfinite(self):
        for x in [pd.NA, None, " N/A ", "--", np.nan]:
            self.assertTrue(is_missing(x))
        for x in [0, False, "00", "na-02"]:
            self.assertFalse(is_missing(x))
        for x in [
            True,
            False,
            "1e6",
            "12,34",
            "0.0000000000000000000000000000000000000000000000000000000012345678910111213",
            "1,2,3",
            "9999999999999999",
            np.inf,
            "nan",
        ]:
            self.assertIsNone(parse_number(x))
        self.assertEqual(parse_number("1,234.50"), 1234.5)

    def test_currency_agreement(self):
        for value, code in [
            ("$4", None),
            ("€4", "CAD"),
            ("USD 4 EUR", "USD"),
            ("CAD 2", "XYZ"),
            ("£2", "USD"),
        ]:
            self.assertIsNone(parse_price(value, code)[0])
        self.assertEqual(parse_price("US$2,250.40", "usd")[0], 2250.4)
        self.assertEqual(parse_price("2 EUR", "EUR")[0], 2)

    def test_paired_measurements_and_aliases(self):
        clean, _ = clean_dataset(sample(), ALL)
        self.assertEqual(clean.category.tolist(), ["Electronics", "Office Supplies"])
        self.assertEqual(clean.unit.tolist(), ["kg", "kg"])
        self.assertAlmostEqual(clean.weight[0], 0.45359237)
        self.assertAlmostEqual(clean.weight[1], 0.000005)
        self.assertEqual(clean.product_id.tolist(), ["001", "aBc-02"])
        self.assertEqual(clean.product_name[0], "USB-C")
        reloaded = read_uploaded_dataset(csv_bytes(clean), "x.csv")
        self.assertEqual(parse_number(reloaded.weight[1]), 0.000005)

    def test_keep_ambiguous_codes_and_negative_mass(self):
        raw = pd.DataFrame(
            {
                "product_id": ["NA", "iPhone-X"],
                "weight": [-1, 3],
                "unit": ["g", "litres"],
            },
            dtype=object,
        )
        clean, log = clean_dataset(raw, ALL)
        pd.testing.assert_frame_equal(clean, raw)
        self.assertTrue(log.empty)

    def test_outlier_is_grouped_and_diagnostic(self):
        df = pd.DataFrame(
            {
                "category": ["tech"] * 21,
                "currency": ["CAD"] * 20 + ["USD"],
                "price": [*range(1, 20), 900, 10000],
            }
        )
        report = assess_quality(df)
        f = report["findings"]
        self.assertEqual(
            f.loc[f.rule == "statistical_price_outlier", "row"].tolist(), [20]
        )
        self.assertEqual(report["scores"]["Validity"], 100)

    def test_exact_opportunities(self):
        r = assess_quality(
            pd.DataFrame({"product_id": ["A", "A", None], "quantity": [-2, 1, None]})
        )
        self.assertEqual(r["opportunities"]["Completeness"], 18)
        self.assertEqual(r["failures"]["Completeness"], 14)
        self.assertEqual(r["opportunities"]["Validity"], 4)
        self.assertEqual(r["failures"]["Validity"], 1)
        self.assertEqual(r["opportunities"]["Uniqueness"], 5)
        self.assertEqual(r["failures"]["Uniqueness"], 2)
        self.assertEqual(r["scores"]["Uniqueness"], 60)

    def test_unavailable_dimensions(self):
        counts = {"Completeness": 1, "Validity": 0, "Uniqueness": 0, "Consistency": 0}
        scores, overall = calculate_scores(counts, counts)
        self.assertIsNone(scores["Validity"])
        self.assertEqual(overall, 0)
        with self.assertRaises(ValueError):
            calculate_scores(counts, dict(counts, Validity=1))
        self.assertIsNone(assess_quality(pd.DataFrame({"other": [1]}))["overall"])
        self.assertIsNone(assess_quality(generate_demo_catalogue(0))["overall"])

    def test_large_frame(self):
        raw = pd.DataFrame(
            {
                "product_id": [f"P{i:06}" for i in range(MAX_ROWS)],
                "quantity": np.arange(MAX_ROWS),
            }
        )
        result = assess_quality(read_uploaded_dataset(csv_bytes(raw), "large.csv"))
        self.assertEqual(result["rows"], MAX_ROWS)
        self.assertEqual(result["duplicate_ids"], 0)
        self.assertEqual(result["scores"]["Validity"], 100)


class Workflow(unittest.TestCase):
    def setUp(self):
        self.w = Workspace(sample(), "Sample")

    def test_preview_and_stale_configuration(self):
        w = self.w
        p = w.propose(ALL)
        self.assertEqual(p.frame.unit.iloc[0], "kg")
        pd.testing.assert_frame_equal(w.current, w.original)
        self.assertTrue(w.audit.empty)
        with self.assertRaises(ValueError):
            w.apply({})
        w.review(2, "price", "Manual", "20")
        self.assertIsNone(w.preview)
        with self.assertRaises(ValueError):
            w.apply(ALL)
        self.assertFalse(w.report["findings"].rule.eq("negative_price").any())

    def test_rejected_change_is_protected(self):
        w = self.w
        w.review(1, "unit", "Rejected")
        w.propose(ALL)
        w.apply(ALL)
        self.assertEqual(w.current.unit[0], "lb")
        self.assertEqual(w.current.weight[0], 1)
        self.assertEqual(w.decisions[1, "unit"], "Rejected")
        w.review(1, "unit", "Accepted")
        self.assertEqual(w.current.unit[0], "kg")
        self.assertAlmostEqual(w.current.weight[0], 0.45359237)
        self.assertEqual(w.audit.tail(2).column.tolist(), ["weight", "unit"])

    def test_manual_reset_and_undo(self):
        w = self.w
        w.review(2, "price", "Manual", "25.00")
        w.propose(ALL)
        w.apply(ALL)
        self.assertEqual(w.current.price[1], 25)
        self.assertEqual(w.raw.price[1], "-10")
        changed = w.current.copy()
        w.reset()
        pd.testing.assert_frame_equal(w.current, w.original)
        self.assertEqual(w.decisions, {})
        self.assertEqual(w.modified, 0)
        w.undo()
        pd.testing.assert_frame_equal(w.current, changed)
        self.assertEqual(
            w.audit.action.unique().tolist(), ["Manual", "Cleaning", "Reset", "Undo"]
        )
        self.assertTrue(w.audit.utc.notna().all())

    def test_separate_sessions(self):
        other = Workspace(self.w.raw, "Other")
        self.w.review(1, "category", "Accepted")
        self.assertEqual(other.current.category[0], "tech")
        self.assertTrue(other.audit.empty)

    def test_review_does_not_hide_failures(self):
        w = self.w
        w.review(2, "price", "Reviewed")
        self.assertEqual(w.before["issue_count"], w.report["issue_count"])
        self.assertEqual(w.decisions[2, "price"], "Reviewed")
        w.undo()
        self.assertFalse(w.decisions)
        with self.assertRaises(ValueError):
            w.review(1, "category", "Manual", "")

    def test_default_demo_round_trips(self):
        w = Workspace(generate_demo_catalogue(), "Demo")
        w.propose(ALL)
        w.apply(ALL)
        self.assertEqual(len(w.current), 2562)
        self.assertTrue(w.propose(ALL).audit.empty)
        for data, name in [
            (csv_bytes(w.current), "x.csv"),
            (workbook_bytes(w), "x.xlsx"),
        ]:
            with self.subTest(name=name):
                raw = read_uploaded_dataset(data, name)
                self.assertEqual(raw.shape, w.current.shape)
                self.assertEqual(list(raw.columns), list(w.current.columns))
                for field in w.current:
                    for a, b in zip(w.current[field], raw[field]):
                        if is_missing(a):
                            self.assertTrue(is_missing(b))
                        elif isinstance(a, (float, int)):
                            self.assertAlmostEqual(float(b), a, places=10)
                        else:
                            self.assertEqual(a, b)
                report = assess_quality(raw)
                self.assertEqual(report["issue_count"], w.report["issue_count"])
                self.assertAlmostEqual(report["overall"], w.report["overall"])
