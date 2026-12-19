"""Preview and apply deterministic rules against the current working copy."""

import streamlit as st

from src.reporting import create_score_table
from src.schema import CLEANING_OPTIONS
from src.scoring import compare_assessments
from src.values import format_score

from .common import history, metrics, navigate_after, table, title


def controls(w):
    with st.container(horizontal=True):
        if st.button(
            "Undo last action", icon=":material/undo:", disabled=w.previous is None
        ):
            w.undo()
            navigate_after("Last action undone. History retained.")
        if st.button(
            "Reset to original",
            icon=":material/restart_alt:",
            disabled=not (w.modified or w.decisions),
        ):
            w.reset()
            navigate_after("Original values restored. History retained.")


def studio(w):
    with st.container(key="panel_settings"):
        title("Standardization rules", "Working copy")
        st.caption(
            "Preview changes before applying. Rejected suggestions stay protected. No rows are deleted or currencies exchanged."
        )
        cols = st.columns(2)
        options = {}
        for i, (key, text) in enumerate(CLEANING_OPTIONS.items()):
            options[key] = cols[i % 2].checkbox(text, value=True, key="rule_" + key)
        with st.container(horizontal=True):
            if st.button(
                "Preview changes",
                type="primary",
                icon=":material/visibility:",
                disabled=not any(options.values()),
            ):
                with st.spinner("Applying rules to a separate copy…"):
                    w.propose(options)
            controls(w)
    p = w.preview
    if p and p.options != options:
        st.info("Rules changed. Preview again to see the new proposal.")
    elif p and p.audit.empty:
        st.success("No further changes under the selected rules.")
    elif p:
        with st.container(key="panel_before"):
            title("Proposed changes", f"{p.audit.row.nunique():,} records affected")
            delta = compare_assessments(w.report, p.report)
            st.write(
                f"**{len(p.audit):,} operations** · {delta['resolved']:,} resolved · {delta['new']:,} new · {p.report['issue_count']:,} remaining"
            )
            st.write(
                f"Quality score **{format_score(w.report['overall'])} → {format_score(p.report['overall'])}** · Records for review **{w.report['review_rows']:,} → {p.report['review_rows']:,}**"
            )
            summary = (
                p.audit.groupby("operation")
                .agg(Changes=("row", "size"), Records=("row", "nunique"))
                .reset_index()
            )
            table(summary, "Changes and affected records by transformation", 390)
            ops = st.multiselect("Inspect operations", summary.operation)
            table(
                p.audit[p.audit.operation.isin(ops)] if ops else p.audit,
                "Proposed cell changes with original and corrected values",
            )
            with st.expander("Projected scores and unresolved issues"):
                table(
                    create_score_table(w.report, p.report).round(3),
                    "Working and projected quality dimensions",
                )
                table(p.report["findings"].head(1000), "First 1,000 remaining findings")
            if st.button("Apply changes", type="primary", icon=":material/check:"):
                w.apply(options)
                navigate_after(
                    f"Applied {len(p.audit):,} operations. All {len(w.current):,} records retained."
                )
    if w.revision:
        delta = compare_assessments(w.before, w.report)
        metrics(
            [
                (
                    "Original score",
                    format_score(w.before["overall"]),
                    "At import",
                    "database",
                    "blue",
                ),
                (
                    "Current score",
                    format_score(w.report["overall"]),
                    f"{w.modified:,} records changed",
                    "shield-check",
                    "teal",
                ),
                (
                    "Resolved",
                    f"{delta['resolved']:,}",
                    f"{delta['new']:,} new issues",
                    "circle-check",
                    "teal",
                ),
                (
                    "Remaining",
                    f"{w.report['issue_count']:,}",
                    f"{w.report['review_rows']:,} records to review",
                    "inbox",
                    "orange",
                ),
            ]
        )
        with st.container(key="panel_history"):
            title("Transformation history")
            history(w)
