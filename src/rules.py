"""Validated checks over supplier headers. Each rule gets at most one check per record."""

import operator
from collections import Counter

import pandas as pd

from .configuration import KINDS, validate_rules
from .schema import DIMENSIONS, FINDING_COLUMNS
from .scoring import calculate_scores
from .validation import profile
from .values import (
    ambiguous_comma,
    display_value,
    is_actual_null,
    parse_number,
    parse_price,
)

OPS = {
    "≤": operator.le,
    "<": operator.lt,
    "=": operator.eq,
    "≥": operator.ge,
    ">": operator.gt,
}
DIMENSION = {
    "required": "Completeness",
    "conditional": "Completeness",
    "unique": "Uniqueness",
    "trim": "Consistency",
    "compare": "Consistency",
}


def blank(x):
    return is_actual_null(x) or isinstance(x, str) and not x.strip()


def expectation(item):
    p = item["params"]
    k = item["kind"]
    cols = item["columns"]
    if k == "allowed":
        return "One of " + " | ".join(p["values"])
    if k in ("length", "range"):
        return ("Length" if k == "length" else "Number") + "".join(
            f" {sym} {p[key]}"
            for key, sym in (("min", "≥"), ("max", "≤"))
            if p[key] is not None
        )
    if k == "unique":
        return "Unique combination of " + " + ".join(cols)
    if k == "compare":
        return f"{cols[0]} {p['operator']} {cols[1]}"
    if k == "conditional":
        return f"Required when {cols[1]} equals {p['value']}"
    if k == "prefix":
        return "Starts with " + p["value"]
    if k == "type":
        return "Expected " + p["expected"].lower()
    if k == "price":
        return "Non-negative price" + (
            " matching " + cols[1] if len(cols) > 1 else " without currency indicators"
        )
    return KINDS[k]


def failure(k, p, values, counts):
    """None means pass. The caller excludes non-applicable rows."""
    x = values[0]
    if k in ("required", "conditional"):
        if blank(x):
            return "Value is empty"
    elif k == "unique":
        if counts[tuple(str(v).strip() for v in values)] > 1:
            return "Repeated key"
    elif k == "price":
        if ambiguous_comma(x):
            return "Ambiguous comma in price"
        number, reason = parse_price(*values)
        if reason:
            return reason
        if number < 0:
            return "Negative price"
    elif k == "allowed":
        if str(x) not in p["values"]:
            return "Unlisted value"
    elif k == "prefix":
        if not str(x).startswith(p["value"]):
            return "Prefix mismatch"
    elif k == "trim":
        if str(x) != str(x).strip():
            return "Extra whitespace"
    elif k == "type" and p["expected"] == "Text":
        if not isinstance(x, str):
            return "Not stored as text"
    else:
        if k != "length" and any(map(ambiguous_comma, values)):
            return "Ambiguous comma in number"
        n = len(str(x)) if k == "length" else parse_number(x)
        if n is None:
            return "Expected an unambiguous number"
        if k == "quantity" and (n < 0 or not n.is_integer()):
            return "Invalid quantity"
        if k in ("range", "length") and (
            p["min"] is not None
            and n < p["min"]
            or p["max"] is not None
            and n > p["max"]
        ):
            return "Outside bounds"
        if k == "compare":
            other = parse_number(values[1])
            if other is None:
                return "Second column is not a valid number"
            if not OPS[p["operator"]](n, other):
                return "Comparison failed"
    return None


def evaluate(df, mapping, rules):
    validate_rules(rules, list(df), len(df))
    checks = dict.fromkeys(DIMENSIONS, 0)
    failed = checks.copy()
    findings = []
    summary = []
    gaps = {col: df[col].map(blank) for col in df}
    ids = (
        df[mapping["product_id"]].tolist()
        if "product_id" in mapping
        else [""] * len(df)
    )
    for item in rules:
        kind, cols, p = item["kind"], item["columns"], item["params"]
        dim = DIMENSION.get(kind, "Validity")
        expected = expectation(item)
        messages = {}
        ran = bad = 0
        if item["enabled"]:
            rows = list(df[cols].itertuples(index=False, name=None))
            counts = Counter()
            if kind == "unique":
                counts.update(
                    tuple(str(v).strip() for v in row)
                    for row in rows
                    if not any(map(blank, row))
                )
            for i, row in enumerate(rows):
                if kind == "conditional":
                    if blank(row[1]) or str(row[1]) != p["value"]:
                        continue
                elif kind not in ("required",) and (
                    blank(row[0])
                    or kind in ("unique", "compare")
                    and any(map(blank, row))
                ):
                    continue
                ran += 1
                reason = failure(kind, p, row, counts)
                if reason:
                    bad += 1
                    if reason not in messages:
                        messages[reason] = reason + " · " + expected
                    findings.append(
                        (
                            i + 1,
                            display_value(ids[i]),
                            cols[0],
                            dim,
                            item["severity"],
                            item["name"],
                            " | ".join(map(display_value, row)),
                            messages[reason],
                        )
                    )
        checks[dim] += ran
        failed[dim] += bad
        status = (
            "Disabled"
            if not item["enabled"]
            else "Condition not met"
            if kind == "conditional"
            else "Blank inputs"
        )
        summary.append(
            [
                item["name"],
                ", ".join(cols),
                expected,
                item["severity"],
                ran,
                bad,
                len(df) - ran,
                status if ran < len(df) else "—",
            ]
        )
    issues = pd.DataFrame(findings, columns=FINDING_COLUMNS)
    if findings:
        issues = issues.sort_values(
            ["severity", "row"],
            key=lambda s: (
                s.map({"Error": 0, "Warning": 1, "Info": 2})
                if s.name == "severity"
                else s
            ),
            kind="stable",
        ).reset_index(drop=True)
    counts = issues.severity.value_counts()
    scores, overall = calculate_scores(checks, failed)
    actionable = issues[issues.severity != "Info"]
    num_duplicates = 0
    if "product_id" in mapping:
        keys = pd.Series([str(x).strip() for x in ids if not blank(x)])
        num_duplicates = int(keys.duplicated(keep=False).sum())
    return {
        "scores": scores,
        "overall": overall,
        "opportunities": checks,
        "failures": failed,
        "findings": issues,
        "coverage": pd.DataFrame(
            summary,
            columns=[
                "Rule",
                "Columns",
                "Expected",
                "Severity",
                "Checks",
                "Failed",
                "Skipped",
                "Skip reason",
            ],
        ),
        "rows": len(df),
        "columns": len(df.columns),
        "column_stats": pd.DataFrame(profile(df, gaps, issues)),
        "missing_values": sum(int(mask.sum()) for mask in gaps.values()),
        "missing_required": [],
        "duplicate_rows": int(df.duplicated(keep=False).sum()),
        "duplicate_ids": num_duplicates,
        "issue_count": len(issues),
        "actionable_count": len(actionable),
        "error_count": int(counts.get("Error", 0)),
        "warning_count": int(counts.get("Warning", 0)),
        "info_count": int(counts.get("Info", 0)),
        "review_rows": int(actionable.row.nunique()),
        "affected_rows": int(issues.row.nunique()),
    }
