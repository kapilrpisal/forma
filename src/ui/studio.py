"""Preview and apply deterministic rules against the current working copy."""

import streamlit as st

from src.ingestion import UploadError, check_cell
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
        st.caption(
            "Only mapped columns are cleaned. Custom attributes stay unchanged. Use decimal points. A single comma without a decimal point stays for review. Check these conventions before approval."
        )
        required = {
            "currencies": {"currency"},
            "prices": {"price"},
            "quantities": {"quantity"},
            "units": {"unit", "weight"},
            "stock": {"stock_status"},
        }
        cols = st.columns(2)
        options = {}
        choices = [
            (key, text)
            for key, text in CLEANING_OPTIONS.items()
            if key not in ("categories", "missing")
        ]
        for i, (key, text) in enumerate(choices):
            available = bool(w.assignments) and required.get(key, set()).issubset(
                w.assignments
            )
            options[key] = cols[i % 2].checkbox(
                text,
                value=available and key not in ("stock", "units"),
                disabled=not available,
                key="rule_" + key,
            )
        for field in ("brand", "category"):
            if field in w.assignments:
                with st.expander("Set a " + field + " alias"):
                    st.caption(
                        "Exact match after any selected trimming. Leave both blank to skip."
                    )
                    a, b = st.columns(2)
                    src = a.text_input("Existing " + field, max_chars=160)
                    dst = b.text_input("Approved " + field, max_chars=160)
                    if src or dst:
                        if not src.strip() or not dst.strip() or src == dst:
                            w.preview = None
                            st.warning(
                                "Enter two different non-blank values or clear the alias."
                            )
                            return
                        try:
                            options[field + "_alias"] = (
                                check_cell(src),
                                check_cell(dst),
                            )
                        except UploadError as exc:
                            w.preview = None
                            st.error(str(exc))
                            return
        if not w.assignments:
            st.info(
                "No fields mapped. Load the file with a mapping to use automated changes, or review rule violations directly."
            )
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
        w.preview = None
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
            st.caption(
                "Record numbers start at 1 after the header. A number may look unchanged when converted from text. Original and corrected values below show each operation in order."
            )
            ops = st.multiselect("Inspect operations", summary.operation)
            log = w.supplier_log(p.audit)
            table(
                log[log.operation.isin(ops)] if ops else log,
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
    if not w.audit.empty:
        delta = compare_assessments(w.before, w.report)
        metrics(
            [
                (
                    "Original score",
                    format_score(w.before["overall"]),
                    "Original under current rules",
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
