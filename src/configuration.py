"""Portable supplier settings. Targets are exact source headers, never expressions."""

import json
import math
import re

from .ingestion import UploadError
from .schema import EXPECTED_COLUMNS, MAX_COLUMNS

KINDS = {
    "required": "Required value",
    "unique": "Unique key",
    "allowed": "Allowed values",
    "range": "Numeric range",
    "type": "Expected type",
    "length": "Text length",
    "prefix": "Text prefix",
    "compare": "Compare numbers",
    "conditional": "Required when",
    "price": "Price and currency",
    "quantity": "Whole non-negative quantity",
    "trim": "No surrounding whitespace",
}
OPERATORS = ("≤", "<", "=", "≥", ">")
SEVERITIES = ("Error", "Warning", "Info")
MAX_RULES = 24
MAX_CONFIG = 128 * 1024


def rule(name, kind, columns, severity="Error", enabled=True, **params):
    return {
        "name": name,
        "kind": kind,
        "columns": columns,
        "severity": severity,
        "enabled": enabled,
        "params": params,
    }


def defaults(mapping):
    items = []
    for key, label in (
        ("product_id", "SKU"),
        ("product_name", "title"),
        ("price", "price"),
    ):
        if key in mapping:
            items.append(rule("Require " + label, "required", [mapping[key]]))
    if "product_id" in mapping:
        items.append(rule("Unique SKU", "unique", [mapping["product_id"]]))
    if "price" in mapping:
        items.append(
            rule(
                "Check price and currency",
                "price",
                [mapping[k] for k in ("price", "currency") if k in mapping],
            )
        )
    if "quantity" in mapping:
        items.append(rule("Check quantity", "quantity", [mapping["quantity"]]))
    if "product_name" in mapping:
        items.append(rule("Trim title", "trim", [mapping["product_name"]], "Warning"))
    return items


def require(
    ok, message="Invalid settings. Use a version 1 JSON file downloaded from Forma."
):
    if not ok:
        raise UploadError(message)


def string(x, size=120):
    return (
        isinstance(x, str)
        and 0 < len(x) <= size
        and x.strip()
        and not re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]", x)
    )


def validate_rules(rules, headers, rows=0):
    require(type(rules) is list and len(rules) <= MAX_RULES, "Use up to 24 rules.")
    used = set()
    count = 0
    for item in rules:
        require(
            type(item) is dict
            and set(item)
            == {"name", "kind", "columns", "params", "severity", "enabled"}
        )
        name, kind, columns, p = (
            item[k] for k in ("name", "kind", "columns", "params")
        )
        require(
            string(name, 80) and name == name.strip() and name.casefold() not in used,
            "Give each rule a different name of 1–80 characters.",
        )
        used.add(name.casefold())
        require(
            isinstance(kind, str) and kind in KINDS,
            "Unknown rule type. Choose a supported condition.",
        )
        require(
            item["severity"] in SEVERITIES
            and type(item["enabled"]) is bool
            and type(p) is dict
        )
        count += int(item["enabled"])
        sizes = (
            range(1, 6)
            if kind == "unique"
            else (2,)
            if kind in ("compare", "conditional")
            else (1, 2)
            if kind == "price"
            else (1,)
        )
        require(
            type(columns) is list
            and len(columns) in sizes
            and all(string(x) for x in columns)
            and len(set(columns)) == len(columns),
            f"{name} needs the correct number of distinct source columns.",
        )
        for col in columns:
            require(
                col in headers,
                f"Missing column “{col}” for {name}. Restore the header or edit the rule.",
            )
        if kind in ("range", "length"):
            require(set(p) == {"min", "max"})
            bounds = [v for v in (p["min"], p["max"]) if v is not None]
            require(
                bounds
                and all(
                    type(v) in (int, float) and abs(v) <= 1e15 and math.isfinite(v)
                    for v in bounds
                )
                and bounds[0] <= bounds[-1],
                "Set at least one finite bound. Minimum cannot exceed maximum.",
            )
            if kind == "length":
                require(
                    all(type(v) is int and 0 <= v <= 1024 for v in bounds),
                    "Use whole lengths from 0 to 1,024.",
                )
        elif kind == "allowed":
            require(
                set(p) == {"values"}
                and type(p["values"]) is list
                and 1 <= len(p["values"]) <= 50
                and all(string(x, 160) for x in p["values"]),
                "Enter 1–50 allowed values, one per line.",
            )
        elif kind == "compare":
            require(
                set(p) == {"operator"} and p["operator"] in OPERATORS,
                "Choose a supported numeric comparison.",
            )
        elif kind == "type":
            require(
                set(p) == {"expected"} and p["expected"] in ("Number", "Text"),
                "Choose Number or Text.",
            )
        elif kind in ("prefix", "conditional"):
            require(
                set(p) == {"value"} and string(p["value"], 160),
                "Enter a match value of 1–160 characters.",
            )
        else:
            require(not p)
    require(
        rows * count <= 120000,
        "Limit enabled rules × rows to 120,000. Disable some rules or split the file.",
    )


def validate(config, headers, rows):
    require(
        type(config) is dict
        and set(config) == {"version", "columns", "mapping", "rules"}
    )
    require(
        type(config["version"]) is int and config["version"] == 1,
        "Unsupported configuration version. Use Forma version 1.",
    )
    saved = config["columns"]
    require(
        type(saved) is list
        and 1 <= len(saved) <= MAX_COLUMNS
        and all(string(x) for x in saved)
        and len(saved) == len(set(saved))
    )
    missing = [x for x in saved if x not in headers]
    require(
        not missing,
        "Missing or renamed supplier columns — "
        + ", ".join(missing)
        + ". Restore those headers or remove this configuration and map the file again.",
    )
    m = config["mapping"]
    require(
        type(m) is dict
        and set(m) <= set(EXPECTED_COLUMNS)
        and all(x in saved for x in m.values())
        and len(set(m.values())) == len(m),
        "Each mapped field must have a different source header.",
    )
    validate_rules(config["rules"], saved, rows)
    return config


def unique_keys(pairs):
    require(
        len(dict(pairs)) == len(pairs),
        "Duplicate JSON keys. Download a fresh configuration.",
    )
    return dict(pairs)


def read_config(data, headers, rows):
    require(len(data) <= MAX_CONFIG, "Choose a configuration up to 128 KB.")
    try:
        config = json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique_keys)
    except UploadError:
        raise
    except (ValueError, RecursionError):
        raise UploadError(
            "Cannot read JSON. Use a UTF-8 configuration exported by Forma."
        ) from None
    return validate(config, list(headers), rows)


def config_bytes(raw, mapping, rules):
    config = {"version": 1, "columns": list(raw), "mapping": mapping, "rules": rules}
    validate(config, list(raw), len(raw))
    data = json.dumps(config, ensure_ascii=False, indent=2, allow_nan=False).encode(
        "utf8"
    )
    require(
        len(data) <= MAX_CONFIG,
        "Shorten the rule set so the configuration fits within 128 KB.",
    )
    return data
