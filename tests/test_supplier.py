"""Reproducible supplier workflow. All fixtures are synthetic and in memory."""

import copy
import io
import json
import unittest

import pandas as pd
from openpyxl import Workbook

from src.configuration import config_bytes, defaults, read_config, rule
from src.demo import supplier_sample
from src.ingestion import (
    UploadError,
    mapping_candidates,
    read_uploaded_dataset,
    suggested_mapping,
)
from src.reporting import csv_bytes
from src.rules import evaluate
from src.workspace import Workspace


def supplier_book():
    book = Workbook()
    book.active.title = "Instructions"
    book.active.append(["Select the shipment"])
    sheet = book.create_sheet("Shipment")
    sheet.append(
        [
            "Ref No",
            "Display label",
            "List",
            "Offer",
            "Denom",
            "Finish",
            "Variant",
            "Model",
            "Dept",
            "Note",
        ]
    )
    sheet.append(
        [17, "  Lamp  ", 25, 20, "cad", "Matt", "M", None, "Electronics", "=literal"]
    )
    sheet["A2"].number_format = "00000"
    sheet["J2"].data_type = "s"
    sheet.append(
        [
            "00019",
            "Mouse",
            "USD 3",
            5,
            "CAD",
            "  Keep  ",
            "M",
            "A1",
            "Electronics",
            "@unchanged",
        ]
    )
    sheet.append(
        ["00019", "Mouse plus", 15, 19, "CAD", "Gloss", "M", "A2", "Electronics", "OK"]
    )
    stream = io.BytesIO()
    book.save(stream)
    return stream.getvalue()


MAPPING = {
    "product_id": "Ref No",
    "product_name": "Display label",
    "price": "List",
    "currency": "Denom",
    "category": "Dept",
}


def shipment():
    return read_uploaded_dataset(supplier_book(), "shipment.xlsx", "Shipment")


class SupplierRules(unittest.TestCase):
    def test_supplier_sample(self):
        data = read_uploaded_dataset(csv_bytes(supplier_sample()), "download.csv")
        mapping = suggested_mapping(data)
        report = evaluate(data, mapping, defaults(mapping))
        self.assertEqual(data.iloc[0, 0], "00017")
        self.assertEqual((report["issue_count"], report["affected_rows"]), (6, 6))
        self.assertEqual(sum(report["opportunities"].values()), 55)
        self.assertAlmostEqual(
            report["overall"], (100 * 23 / 24 + 75 + 100 * 13 / 15 + 87.5) / 4
        )

    def test_header_candidates_and_padded_numeric_id(self):
        self.assertEqual(
            mapping_candidates(pd.DataFrame(columns=["SKU", "Item Code"]))[
                "product_id"
            ],
            ["SKU", "Item Code"],
        )
        self.assertEqual(shipment()["Ref No"].tolist(), ["00017", "00019", "00019"])

    def test_custom_checks_and_portability(self):
        data = shipment()
        rules = [
            rule("Composite", "unique", ["Ref No", "Variant"]),
            rule(
                "Model required", "conditional", ["Model", "Dept"], value="Electronics"
            ),
            rule("Offer cap", "compare", ["Offer", "List"], operator="≤"),
            rule("Palette", "allowed", ["Finish"], "Warning", values=["Matt", "Gloss"]),
            rule("Band", "range", ["Offer"], min=8, max=19),
            rule("List valid", "type", ["List"], expected="Number"),
            rule("Is text", "type", ["Offer"], expected="Text"),
            rule("Width", "length", ["Ref No"], min=5, max=5),
            rule("Prefix", "prefix", ["Model"], value="A1"),
            rule("Disabled", "required", ["Model"], enabled=False),
        ]
        report = evaluate(data, MAPPING, rules)
        self.assertEqual(
            report["coverage"].Failed.tolist(), [2, 1, 2, 1, 2, 1, 3, 0, 1, 0]
        )
        self.assertEqual(
            report["coverage"].Skipped.tolist(), [0, 0, 0, 0, 0, 0, 0, 0, 1, 3]
        )
        self.assertEqual(report["affected_rows"], 3)
        restored = read_config(
            config_bytes(data, MAPPING, rules), list(data)[::-1], len(data)
        )
        again = evaluate(data, restored["mapping"], restored["rules"])
        pd.testing.assert_frame_equal(report["findings"], again["findings"])

    def test_composite_is_a_tuple(self):
        data = pd.DataFrame(
            {"code": ["1", "1", "1x", "1"], "size": ["M", "S", "S", " M "]}
        )
        self.assertEqual(
            evaluate(data, {}, [rule("Variants", "unique", ["code", "size"])])[
                "findings"
            ].row.tolist(),
            [1, 4],
        )

    def test_unavailable(self):
        data = shipment()
        for rules in (
            [],
            [rule("Skip", "required", ["List"], enabled=False)],
            [rule("Only toys", "conditional", ["Offer", "Dept"], value="Toys")],
        ):
            self.assertIsNone(evaluate(data, MAPPING, rules)["overall"])

    def test_reject_bad_config(self):
        data = shipment()
        saved = config_bytes(data, MAPPING, defaults(MAPPING))
        with self.assertRaisesRegex(UploadError, "Display label"):
            read_config(saved, data.drop(columns="Display label"), len(data))
        for bad in (b"[]", b"{", b'{"a":1,"a":2}', b"[]" * 70000):
            with self.assertRaises(UploadError):
                read_config(bad, data, len(data))
        for update in (
            {"version": 2},
            {"version": True},
            {"extra": 1},
            {"mapping": {"price": []}},
            {"rules": [rule("x", "range", ["List"], min=10, max=9)]},
            {"rules": [rule("x", "compare", ["Offer", "List"], operator="eval")]},
            {"rules": [rule("x", "custom", ["List"])]},
            {"rules": [rule("x", "required", ["Unknown"])]},
            {"rules": [rule("x", "required", ["List"], enabled="false")]},
            {"rules": [rule("x", "required", ["List"], payload="test")]},
        ):
            with self.assertRaises(UploadError):
                read_config(
                    json.dumps(json.loads(saved) | update).encode(), data, len(data)
                )

    def test_rule_change_invalidates_preview_and_rechecks_original(self):
        w = Workspace(shipment(), "shipment", MAPPING, rules=defaults(MAPPING))
        options = {"whitespace": True}
        w.propose(options)
        updated = copy.deepcopy(w.rules)
        updated.append(rule("Offer", "range", ["Offer"], min=21, max=None))
        w.set_rules(updated)
        self.assertEqual(w.before["issue_count"], w.report["issue_count"])
        self.assertIsNone(w.preview)
        with self.assertRaises(ValueError):
            w.apply(options)
