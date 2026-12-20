"""No-code editor for the same versioned data used by the evaluator."""

import pandas as pd
import streamlit as st

from src.configuration import KINDS, OPERATORS, SEVERITIES, config_bytes, rule
from src.ingestion import UploadError
from src.rules import expectation

from .common import download, link, navigate_after, table, title


def rule_table(rules):
    table(
        pd.DataFrame(
            [
                {
                    "Name": r["name"],
                    "Enabled": r["enabled"],
                    "Columns": ", ".join(r["columns"]),
                    "Condition": expectation(r),
                    "Severity": r["severity"],
                }
                for r in rules
            ]
        ),
        "Configured rules, supplier columns and expected values",
    )


def save_settings(w):
    download(
        "Download configuration",
        config_bytes(w.raw, w.assignments, w.rules),
        "supplier.json",
        "application/json",
    )


def edit_rule(w):
    options = [None, *range(len(w.rules))]
    idx = st.selectbox(
        "Choose a rule",
        options,
        format_func=lambda i: "Add new rule" if i is None else w.rules[i]["name"],
        key=f"choose_{w.revision}",
    )
    initial = w.rules[idx] if idx is not None else rule("", "required", [])
    key = f"edit_{idx}_{w.revision}"
    kinds = list(KINDS)
    kind = st.selectbox(
        "Condition",
        kinds,
        index=kinds.index(initial["kind"]),
        format_func=lambda k: KINDS[k],
        key=key + "_kind",
    )
    p = initial["params"] if kind == initial["kind"] else {}
    fields = list(w.raw)
    cols = initial["columns"]

    def field(label, i=0, optional=False):
        choices = ([None] if optional else []) + fields
        default = (
            cols[i]
            if len(cols) > i
            else choices[min(i, len(choices) - 1)]
            if not optional
            else None
        )
        return st.selectbox(
            label,
            choices,
            index=choices.index(default),
            format_func=lambda x: x if x is not None else "No currency column",
            key=f"{key}_{kind}_{i}",
        )

    with st.form(key + "_" + kind, border=False):
        name = st.text_input(
            "Rule name",
            initial["name"],
            max_chars=80,
            placeholder="e.g. Sale price within list price",
            key=key + "_name",
        )
        params = {}
        if kind == "unique":
            targets = st.multiselect(
                "Key columns",
                fields,
                default=cols,
                max_selections=5,
                help="Select one column or combine up to five, such as SKU and Size.",
            )
        else:
            targets = [field("Target column")]
        if kind == "compare":
            params["operator"] = st.selectbox(
                "Operator", OPERATORS, index=OPERATORS.index(p.get("operator", "≤"))
            )
            targets.append(field("Compare with", 1))
        elif kind == "conditional":
            targets.append(field("Required when this column", 1))
            params["value"] = st.text_input("Equals", p.get("value", ""), max_chars=160)
        elif kind == "prefix":
            params["value"] = st.text_input(
                "Starts with", p.get("value", ""), max_chars=160
            )
        elif kind == "price":
            other = field("Currency column", 1, True)
            if other is not None:
                targets.append(other)
        elif kind in ("range", "length"):
            for col, k, label in zip(
                st.columns(2), ("min", "max"), ("Minimum", "Maximum")
            ):
                params[k] = col.number_input(
                    label,
                    value=float(p[k])
                    if kind == "range" and p.get(k) is not None
                    else p.get(k),
                    step=1 if kind == "length" else 0.01,
                    placeholder="No bound",
                    key=f"{key}_{kind}_{k}",
                )
        elif kind == "type":
            params["expected"] = st.segmented_control(
                "Expected type",
                ["Number", "Text"],
                default=p.get("expected", "Number"),
                required=True,
            )
            st.caption(
                "Number accepts numeric strings. Text checks storage type, so CSV cells count as text."
            )
        elif kind == "allowed":
            params["values"] = [
                x
                for x in st.text_area(
                    "Allowed values, one per line", "\n".join(p.get("values", []))
                ).splitlines()
                if x
            ]
        a, b = st.columns(2, vertical_alignment="center")
        severity = a.selectbox(
            "Severity", SEVERITIES, index=SEVERITIES.index(initial["severity"])
        )
        enabled = b.checkbox("Enabled", value=initial["enabled"])
        with st.container(horizontal=True):
            save = st.form_submit_button("Save rule", type="primary")
            remove = idx is not None and st.form_submit_button("Remove rule")
    if save or remove:
        rules = w.rules.copy()
        change = rule(name.strip(), kind, targets, severity, enabled, **params)
        if remove:
            rules.pop(idx)
        elif idx is None:
            rules.append(change)
        else:
            rules[idx] = change
        try:
            w.set_rules(rules)
        except UploadError as error:
            st.text(str(error))
            return
        navigate_after(
            ("Rule removed." if remove else "Rule saved.")
            + f" Rechecked both versions. {w.report['issue_count']:,} current violations."
        )


def builder(w):
    with st.container(key="panel_builder"):
        title("Add or edit a rule", "Up to 24 rules")
        st.caption(
            "Choose any supplier column. Saving checks both the original and working catalogue, and clears any cleaning preview."
        )
        edit_rule(w)
    with st.container(key="panel_config"):
        title("Validation rules", f"{sum(r['enabled'] for r in w.rules)} enabled")
        if w.rules:
            rule_table(w.rules)
        else:
            st.info("No rules yet. Add a rule above to start checking records.")
        with st.container(horizontal=True):
            save_settings(w)
            link("View quality report", "Quality Report", "analytics", True)
        st.caption(
            "The JSON contains headers, mappings and rule parameters. To reuse it, choose Upload and open Reuse mapping and rules below the source preview."
        )
        table(w.mapping, "Confirmed supplier mapping and working names")
