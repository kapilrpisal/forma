"""Stage supplier data before replacing any active catalogue."""

import hashlib

import streamlit as st

from src.configuration import config_bytes, defaults, read_config
from src.demo import supplier_sample
from src.ingestion import (
    UploadError,
    mapping_candidates,
    preferred_sheet,
    read_uploaded_dataset,
    worksheets,
)
from src.reporting import csv_bytes
from src.schema import EXPECTED_COLUMNS
from src.workspace import Workspace

from .common import download, link, table, title


def replace_workspace(workspace=None):
    st.session_state.clear()
    if workspace is not None:
        st.session_state.workspace = workspace
    st.session_state.page = "Overview" if workspace else "Upload"
    st.rerun()


def mapping(raw, name, token):
    candidates = mapping_candidates(raw)
    saved = None
    with st.expander("Reuse mapping and rules · JSON", expanded=False):
        file = st.file_uploader(
            "Saved supplier configuration",
            type=["json"],
            max_upload_size=1,
            key="settings_" + token,
        )
        if file is not None:
            data = file.getvalue()
            saved = read_config(data, raw.columns, len(raw))
            token += hashlib.sha256(data).hexdigest()
            if list(raw) != saved["columns"]:
                st.info(
                    "Order or extra columns changed. Matches use exact header names. New columns stay in the export."
                )
                st.text(
                    "New columns — "
                    + ", ".join(x for x in raw if x not in saved["columns"])
                )
            st.success(
                f"Matched saved headers. Review the mapping and {len(saved['rules'])} rules before loading."
            )
    title("Match your columns", "Confirm before loading")
    st.caption(
        "Choose one supplier column per field. Skip anything you don't need. All columns stay in your file and can have rules."
    )
    choices = [None, *raw.columns]
    assignments = {}
    ambiguous = []
    columns = st.columns(2)
    for i, key in enumerate(EXPECTED_COLUMNS):
        matches = candidates[key]
        guess = matches[0] if len(matches) == 1 else None
        if saved is not None:
            guess = saved["mapping"].get(key)
        field = {
            "product_id": "SKU / product ID",
            "product_name": "Title / product name",
        }.get(key, key.replace("_", " ").capitalize())
        if len(matches) > 1:
            ambiguous.append(field + " (" + ", ".join(matches) + ")")
        value = columns[i % 2].selectbox(
            field,
            choices,
            index=choices.index(guess),
            format_func=lambda x: "Skip mapping" if x is None else x,
            key=f"map_{token}_{key}",
        )
        if value is not None:
            assignments[key] = value
    if ambiguous:
        st.text("Multiple possible matches for " + " · ".join(ambiguous))
        if not st.checkbox(
            "I confirm my choices, including skipped matches", key="confirmed_" + token
        ):
            return
    if len(set(assignments.values())) != len(assignments):
        st.warning("Use each supplier column once. Skip one of the repeated choices.")
        return
    if saved is None:
        mode = st.segmented_control(
            "Validation rules",
            ["Suggested rules", "Start blank"],
            default="Suggested rules",
            required=True,
            key="initial_" + token,
        )
        rules = defaults(assignments) if mode == "Suggested rules" else []
    else:
        rules = saved["rules"]
        st.info(
            "Using saved rules by supplier header. Remove the JSON to return to suggestions."
        )
    if rules:
        with st.expander(f"Review {len(rules)} rules"):
            from .builder import rule_table

            rule_table(rules)
    else:
        st.caption(
            "No checks selected. Use Rules after loading to create checks for any column."
        )
    if "workspace" in st.session_state:
        st.warning(
            "Loading replaces the open catalogue and its history. Export your work first."
        )
    if st.button("Load catalogue", type="primary", icon=":material/check:"):
        with st.spinner("Checking your catalogue…"):
            config_bytes(raw, assignments, rules)
            replace_workspace(Workspace(raw, name, assignments, rules=rules))


def upload(w=None):
    st.title("Upload a catalogue", anchor=False)
    st.write(
        "Check supplier data against your rules, approve corrections and export the original layout."
    )
    with st.container(key="panel_upload"):
        file = st.file_uploader(
            "**Drop a supplier file here or choose Upload to browse**",
            type=["csv", "xlsx"],
            key="catalogue_upload",
            help="Start with unique headers on the first row. Paste Excel formulas as values.",
        )
        st.caption(
            "CSV or values-only XLSX · 5 MB · 10,000 rows · 50 columns · 120,000 cells · 1,024 characters per value"
        )
        if file is None:
            st.divider()
            with st.container(horizontal=True, vertical_alignment="center"):
                download(
                    "Download sample CSV",
                    lambda: csv_bytes(supplier_sample()),
                    "sample.csv",
                )
                st.caption(
                    "Try eight fictional products. Download the sample, then upload it above."
                )
    st.caption(
        "On the public site, the host server processes files in session memory. Use synthetic, public or non-confidential data. Export before refreshing or clearing the workspace."
    )
    if w is not None:
        link("Return to active catalogue", "Overview", "arrow_back")
    if file is None:
        with st.expander("Preparing a supplier spreadsheet"):
            st.write(
                "Use one product per row with unique column names. Save identifiers as text to retain leading zeros. Forma reads simple Excel masks like 00000, but cannot recover lost digits, custom display formats or formulas. Use a local installation for confidential files."
            )
        return
    try:
        data = file.getvalue()
        token = hashlib.sha256(data).hexdigest()
        sheet = None
        if file.name.lower().endswith(".xlsx"):
            names = worksheets(data)
            sheet = st.selectbox(
                "Worksheet",
                names,
                index=names.index(preferred_sheet(names)),
                key="sheet_" + token,
            )
            token += "_" + str(names.index(sheet))
        raw = read_uploaded_dataset(data, file.name, sheet)
        name = file.name + (f" · {sheet}" if sheet else "")
        with st.container(key="panel_source"):
            title("Source preview", f"{len(raw):,} rows · {len(raw.columns)} columns")
            st.text(name)
            table(raw.head(5), "First five records in supplier order", 200)
        with st.container(key="panel_mapping"):
            mapping(raw, name, token)
    except UploadError as exc:
        st.error(
            "Import paused. Your active catalogue is unchanged."
            if w
            else "Import paused"
        )
        st.text(str(exc))
