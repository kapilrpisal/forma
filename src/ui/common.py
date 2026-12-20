"""Shared controls, safe tables and local brand assets."""

from base64 import b64encode
from functools import lru_cache
from html import escape
from pathlib import Path

import pandas as pd
import streamlit as st

from src.reporting import csv_bytes, spreadsheet_safe_frame
from src.values import is_actual_null

ASSETS = Path(__file__).resolve().parents[2] / "assets"


@lru_cache
def icon(name: str, tone="teal") -> str:
    # Only static, developer-selected Tabler assets are used here.
    color = {
        "teal": "#087768",
        "blue": "#3463b1",
        "orange": "#a65905",
        "rose": "#b34050",
        "gray": "#5b6d80",
    }[tone]
    source = (ASSETS / f"{name}.svg").read_text(encoding="utf8")
    data = b64encode(source.replace("currentColor", color).encode()).decode()
    return f'<img alt="" src="data:image/svg+xml;base64,{data}">'


def go(page):
    st.session_state.page = page


def link(label, page, symbol, primary=False, key=None):
    st.button(
        label,
        icon=f":material/{symbol}:",
        type="primary" if primary else "secondary",
        key=key,
        on_click=go,
        args=(page,),
    )


def navigate_after(message):
    st.session_state.notice = message
    st.rerun()


def heading(title, w):
    tag = "Synthetic demo" if w.demo else "Uploaded data"
    st.html(
        f'<div class="title"><h1>{title}</h1><div class="subtitle">{icon("database")}<span>{escape(w.name)}</span><b>{tag}</b></div></div>'
    )


def title(text, hint=""):
    st.html(
        f'<div class="section"><h2>{escape(text)}</h2><span>{escape(hint)}</span></div>'
    )


def metrics(items):
    parts = []
    for label, value, detail, symbol, tone in items:
        parts.append(
            f'<article><div><i class="{tone}">{icon(symbol, tone)}</i>{escape(label)}</div>'
            f"<strong>{value}</strong><small>{escape(detail)}</small></article>"
        )
    st.html('<div class="metrics">' + "".join(parts) + "</div>")


def table(frame, alt, height=340, **kwargs):
    if frame.empty:
        st.caption("No matching rows.")
        return
    # Also protect Streamlit's built-in grid CSV action.
    safe = spreadsheet_safe_frame(frame)
    for column in safe:
        series = safe[column]
        if series.dtype == object:
            safe[column] = series.map(lambda x: None if is_actual_null(x) else str(x))
    return st.dataframe(
        safe,
        hide_index=True,
        height=min(height, 32 * (len(frame) + 1) + 3),
        row_height=32,
        alt=alt,
        **kwargs,
    )


def download(label, data, name, mime="text/csv", **kwargs):
    if isinstance(data, pd.DataFrame):
        frame = data
        data = lambda: csv_bytes(frame)
    st.download_button(
        label,
        data,
        file_name=f"forma_{name}",
        mime=mime,
        icon=":material/download:",
        on_click="ignore",
        **kwargs,
    )


def search(frame, query):
    if not query.strip():
        return frame
    mask = (
        frame.astype(str)
        .apply(
            lambda x: x.str.contains(query.strip(), case=False, regex=False, na=False)
        )
        .any(axis=1)
    )
    return frame.loc[mask]


def label(rule):
    return rule.replace("_", " ").capitalize()


def history(w):
    if w.audit.empty:
        st.caption("Your decisions and applied changes will appear here.")
        return
    a, b = st.columns(2)
    audit = w.supplier_log(w.audit)
    operations = a.multiselect("Operation", sorted(audit.operation.unique()))
    fields = b.multiselect("Modified field", sorted(audit.column.unique()))
    log = audit
    if operations:
        log = log[log.operation.isin(operations)]
    if fields:
        log = log[log.column.isin(fields)]
    table(log.iloc[::-1].head(1000), "Latest 1,000 matching events in reverse order")
    download("Download matching history", log, "history.csv")
