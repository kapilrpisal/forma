"""Import, mapping, profiling and record queries."""

import hashlib

import streamlit as st

from src.demo import generate_demo_catalogue
from src.ingestion import (
    UploadError,
    preferred_sheet,
    read_uploaded_dataset,
    suggested_mapping,
    worksheets,
)
from src.schema import EXPECTED_COLUMNS, REQUIRED_FIELDS
from src.validation import assess_quality
from src.values import is_missing, parse_number
from src.workspace import Workspace

from .common import download, search, table, title


@st.cache_data(max_entries=1, show_spinner=False)
def demo():
    return generate_demo_catalogue()


def replace_workspace(w):
    # Remove old file widgets, preview settings and filters together.
    for key in list(st.session_state):
        del st.session_state[key]
    st.session_state.workspace = w
    st.session_state.page = "Overview"
    st.rerun()


def mapping(raw, name, fingerprint):
    suggested = suggested_mapping(raw)
    st.caption(
        f"{len(raw):,} records · {len(raw.columns)} columns · {len(suggested)} fields recognized"
    )
    table(raw.head(5), "First five source records before mapping", 200)
    with st.expander(
        "Map columns", expanded=len(set(REQUIRED_FIELDS) - set(suggested)) > 0
    ):
        st.caption(
            "Required fields are marked with *. Unmapped columns are retained as extra data."
        )
        columns = st.columns(2)
        mapping = {}
        choices = [None, *raw.columns]
        for i, field in enumerate(EXPECTED_COLUMNS):
            src = columns[i % 2].selectbox(
                field.replace("_", " ").capitalize()
                + (" *" if field in REQUIRED_FIELDS else ""),
                choices,
                index=choices.index(suggested.get(field)),
                format_func=lambda x: "Unmapped" if x is None else x,
                key=f"map_{fingerprint}_{field}",
            )
            if src is not None:
                mapping[field] = src
    st.caption(
        "Loading replaces this session’s catalogue and history. Download any work you want to keep first."
    )
    if st.button("Load catalogue", type="primary", icon=":material/check:"):
        with st.spinner("Checking catalogue…"):
            replace_workspace(Workspace(raw, name, mapping))


@st.dialog("Import catalogue", width="large")
def upload():
    st.caption(
        "The Streamlit server processes files in session memory. Use non-sensitive data. Limit 5 MB, 10,000 rows, 50 columns and 120,000 data cells."
    )
    file = st.file_uploader(
        "CSV or values-only Excel workbook", type=["csv", "xlsx"], key="upload"
    )
    if file is None:
        download("Download synthetic sample", demo(), "sample.csv")
        return
    try:
        data = file.getvalue()
        sheet = None
        if file.name.lower().endswith(".xlsx"):
            names = worksheets(data)
            sheet = st.selectbox(
                "Worksheet", names, index=names.index(preferred_sheet(names))
            )
        key = hashlib.sha256(data).hexdigest() + str(sheet)
        raw = read_uploaded_dataset(data, file.name, sheet)
        mapping(raw, file.name + (f" · {sheet}" if sheet else ""), key)
    except UploadError as error:
        st.error(str(error))


def explorer(w):
    with st.container(horizontal=True, vertical_alignment="bottom"):
        view = st.selectbox(
            "Dataset version", ["Current", "Original", "Source"], width=160
        )
        download("Sample CSV", demo(), "sample.csv")
    frame = {"Current": w.current, "Original": w.original, "Source": w.raw}[view]
    with st.container(key="panel_records"):
        title("Catalogue records", f"{len(frame):,} rows")
        a, b, c = st.columns([2, 1, 1])
        query = a.text_input(
            "Search records",
            placeholder="Product, ID or supplier",
            icon=":material/search:",
        )
        field = b.selectbox(
            "Search in",
            [None, *frame.columns],
            format_func=lambda x: x or "All columns",
        )
        filt = c.selectbox(
            "Filter field",
            [None, *frame.columns],
            format_func=lambda x: x or "All values",
        )
        filtered = frame
        if filt:
            values = st.multiselect(
                "Keep values", frame[filt].map(str).unique(), key=f"filter_{filt}"
            )
            if values:
                filtered = filtered[filtered[filt].map(str).isin(values)]
        if query:
            match = search(filtered[[field]] if field else filtered, query)
            filtered = filtered.loc[match.index]
        with st.expander("Sorting and missing data"):
            a, b, c = st.columns(3)
            order = a.selectbox(
                "Sort by",
                [None, *frame.columns],
                format_func=lambda x: x or "Source order",
            )
            desc = b.checkbox("Descending")
            gaps = c.checkbox("Only records with gaps")
            if gaps:
                filtered = filtered[filtered.map(is_missing).any(axis=1)]
            if order:

                def sort_values(series):
                    if order in ("price", "weight", "quantity"):
                        return series.map(parse_number)
                    return series.astype(str).str.casefold()

                filtered = filtered.sort_values(
                    order, ascending=not desc, key=sort_values, kind="stable"
                )
        preview = filtered.copy()
        row_label = "Row"
        while row_label in preview:
            row_label += "_"
        preview.insert(0, row_label, preview.index + 1)
        table(preview, "Matching products with one-based source record numbers", 430)
        st.caption(
            f"{len(filtered):,} matching records. Row numbers exclude the header."
        )
        download("Download filtered records", filtered, "filtered.csv")
    with st.container(key="panel_profile"):
        title("Column profile")
        r = (
            w.report
            if view == "Current"
            else w.before
            if view == "Original"
            else assess_quality(frame)
        )
        table(
            r["column_stats"],
            "Data types, missing percentages and unique non-missing values",
            460,
        )
        with st.expander("Source mapping and catalogue schema"):
            table(w.mapping, "Mapping from source names to working columns")
            st.caption("Required fields · " + ", ".join(REQUIRED_FIELDS))
            st.caption(
                "Optional fields · "
                + ", ".join(x for x in EXPECTED_COLUMNS if x not in REQUIRED_FIELDS)
            )
