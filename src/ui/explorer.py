"""Catalogue profiling and record queries."""

import streamlit as st

from src.rules import blank
from src.values import parse_number

from .common import download, search, table, title


def explorer(w):
    with st.container(horizontal=True, vertical_alignment="bottom"):
        view = st.selectbox("Dataset version", ["Current", "Original"], width=160)

    frame = w.supplier(w.current) if view == "Current" else w.raw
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
                filtered = filtered[filtered.map(blank).any(axis=1)]
            if order:

                def sort_values(series):
                    if w.fields[order] in ("price", "weight", "quantity"):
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
        r = w.report if view == "Current" else w.before
        table(r["column_stats"], "Types, missing values and unique counts", 460)
        with st.expander("Source mapping"):
            table(w.mapping, "Supplier fields and internal names")
