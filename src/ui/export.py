"""Prepare a version-consistent package for the active session."""

import streamlit as st

from src.reporting import (
    create_excel_workbook,
    create_score_table,
    create_summary_table,
    create_text_report,
    workbook_bytes,
)
from src.scoring import compare_assessments

from .builder import save_settings
from .common import download, table, title
from .review import queue


def export(w):
    current = w.supplier(w.current)
    audit = w.supplier_log(w.audit)
    comparison = compare_assessments(w.before, w.report)
    summary = create_summary_table(w.before, w.report, comparison, w.modified)
    a, b = st.columns([1, 1])
    with a.container(key="panel_package", height="stretch"):
        title("Excel workbook", "11 worksheets")
        st.caption(
            "The first sheet contains the cleaned supplier catalogue in its original order. Other sheets include findings, rule coverage, audit and source data. Reimport Cleaned Data with your JSON to start a fresh session."
        )
        if st.button("Prepare workbook", type="primary", icon=":material/table_view:"):
            try:
                with st.spinner("Building workbook…"):
                    data = create_excel_workbook(
                        w.raw,
                        w.original,
                        current,
                        w.before,
                        w.report,
                        audit,
                        w.mapping,
                        comparison,
                        w.modified,
                    )
                st.session_state.book = (w.revision, data)
            except ValueError:
                st.warning(
                    "The combined report is too large. Use the separate CSV files below."
                )
        book = st.session_state.get("book")
        if book and book[0] == w.revision:
            download(
                "Download workbook",
                book[1],
                "catalogue.xlsx",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
    with b.container(key="panel_files"):
        title(
            "Catalogue data",
            f"{len(w.current):,} record{'s' if len(w.current) != 1 else ''}",
        )
        st.caption(
            f"Records changed since import · {w.modified:,}. Unresolved values stay in the data."
        )
        download("Current catalogue · CSV", current, "cleaned.csv", width="stretch")
        save_settings(w)
        download(
            "Current catalogue · XLSX",
            lambda: workbook_bytes({"Cleaned Data": current}),
            "cleaned.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch",
        )
        download("Original catalogue · CSV", w.raw, "original.csv", width="stretch")
        download("Column mapping · CSV", w.mapping, "mapping.csv", width="stretch")
    with st.container(key="panel_docs"):
        title("Quality and review")
        a, b = st.columns(2)
        with a:
            download("Executive summary · CSV", summary, "summary.csv", width="stretch")
            download(
                "Quality report · Markdown",
                create_text_report(w.name, w.before, w.report, comparison, w.modified),
                "report.md",
                "text/markdown",
                width="stretch",
            )
            download(
                "Scoring details · CSV",
                create_score_table(w.before, w.report),
                "scores.csv",
                width="stretch",
            )
        with b:
            download("Unresolved issues · CSV", queue(w), "issues.csv", width="stretch")
            download("Transformation audit · CSV", audit, "audit.csv", width="stretch")
            download(
                "Column health · CSV",
                w.report["column_stats"],
                "columns.csv",
                width="stretch",
            )
    st.caption(
        "CSV escapes formula-like text with an apostrophe. Excel stores text literally. Original exports preserve imported values without source styles or formulas."
    )
    with st.expander("Summary preview"):
        table(summary.round(3), "Original and working quality metrics", 560)
