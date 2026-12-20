"""Filter findings and verify changes one record at a time."""

import pandas as pd
import streamlit as st

from src.values import display_value, product_identifier

from .common import download, navigate_after, search, table, title
from .studio import controls


def queue(w):
    f = w.report["findings"].copy()
    f["status"] = [
        w.decisions.get((int(r), w.fields[c]), "Open") if pd.notna(r) else "Schema"
        for r, c in zip(f.row, f.column)
    ]
    return f


def review(w):
    f = queue(w)
    controls(w)
    with st.container(key="panel_queue"):
        title(
            "Findings",
            f"{len(f):,} violations · {w.report['affected_rows']:,} affected rows",
        )
        a, b = st.columns([2, 1])
        query = a.text_input(
            "Search findings",
            icon=":material/search:",
            placeholder="Product ID, value or issue",
        )
        status = b.selectbox("Status", ["All", *sorted(f.status.unique())])
        a, b, c = st.columns(3)
        matches = f if status == "All" else f[f.status == status]
        for col, key, name in [
            (a, "severity", "Severity"),
            (b, "rule", "Rule"),
            (c, "column", "Column"),
        ]:
            selected = col.multiselect(
                name,
                sorted(f[key].unique()),
                format_func=str,
            )
            if selected:
                matches = matches[matches[key].isin(selected)]
        matches = search(matches, query)
        if matches.empty:
            st.info(
                "No matching findings. Clear filters or inspect the quality report."
            )
            return
        shown = (
            matches[
                [
                    "row",
                    "product_id",
                    "severity",
                    "column",
                    "rule",
                    "value",
                    "message",
                    "status",
                ]
            ]
            .head(500)
            .copy()
        )
        shown.columns = [
            "Row",
            "Product ID",
            "Severity",
            "Column",
            "Issue",
            "Value",
            "Expected / reason",
            "Status",
        ]

        def select_issue():
            indices = st.session_state.issue_grid.selection.rows
            if indices:
                selected = shown.iloc[indices[0]]
                if pd.notna(selected["Row"]):
                    st.session_state.inspect = int(selected["Row"])
                    st.session_state.inspected_field = selected["Column"]

        table(
            shown,
            "First 500 matches. Select a row or use the inspector below.",
            227,
            key="issue_grid",
            on_select=select_issue,
            selection_mode="single-row",
        )
        st.caption(
            f"{len(matches):,} matches · Select a row to inspect it below. The grid shows up to 500 matches."
        )
        download("Export filtered queue", matches, "queue.csv")
    records = matches.row.dropna().unique().tolist()
    if not records:
        st.info("Schema issues require a new import with the missing fields mapped.")
        return
    with st.container(key="panel_inspect"):
        title("Record inspector")
        a, b = st.columns(2)
        if st.session_state.get("inspect") not in records:
            st.session_state.pop("inspect", None)
        row = a.selectbox(
            "Source record",
            records,
            key="inspect",
            format_func=lambda x: (
                f"Row {x} · {product_identifier(w.current, x - 1) or 'Missing ID'}"
            ),
        )
        issues = f[f.row == row]
        preferred = [
            x for x in matches[matches.row == row].column.unique() if x in w.fields
        ]
        choices = list(dict.fromkeys([*preferred, *w.raw.columns]))
        field_key = f"field_{row}_{[w.raw.columns.get_loc(x) for x in preferred]}"
        clicked = st.session_state.pop("inspected_field", None)
        if clicked in choices:
            st.session_state[field_key] = clicked
        header = b.selectbox(
            "Field to verify",
            choices,
            key=field_key,
        )
        field = w.fields[header]
        if "product_id" in w.current and "Uniqueness" in issues.dimension.values:
            ids = w.current.product_id.astype(str).str.strip()
            siblings = w.supplier(w.current.loc[ids == ids.at[row - 1]]).copy()
            siblings.index = siblings.index + 1
            siblings.index.name = "Source record"
            with st.expander(f"Compare {len(siblings)} records sharing this ID"):
                table(
                    siblings.reset_index(allow_duplicates=False)
                    if "Source record" not in siblings
                    else siblings,
                    "Products with the same identifier",
                    220,
                )
        for message in issues[issues.column.eq(header)].message.unique():
            st.text(message)
        suggestion = w.suggestion(row, field)
        old = w.original.at[row - 1, field]
        current = w.current.at[row - 1, field]
        comparison = [
            [
                w.headers[x],
                display_value(w.original.at[row - 1, x]),
                display_value(w.current.at[row - 1, x]),
                display_value(suggestion[x]) if x in suggestion else "",
            ]
            for x in w.current
        ]
        st.text(
            f"Original  {display_value(old)}    ·    Current  {display_value(current)}"
        )
        if suggestion:
            st.text(
                "Suggested  "
                + "  ·  ".join(
                    f"{w.headers[k]} → {display_value(v)}"
                    for k, v in suggestion.items()
                )
            )
            with st.container(horizontal=True):
                if st.button(
                    "Accept suggestion",
                    type="primary",
                    icon=":material/check:",
                    key=f"accept_{row}_{w.revision}",
                ):
                    w.review(row, field, "Accepted")
                    navigate_after(
                        f"Accepted suggestion for record {row}. Checks rerun."
                    )
                if st.button(
                    "Reject suggestion",
                    icon=":material/close:",
                    key=f"reject_{row}_{w.revision}",
                ):
                    w.review(row, field, "Rejected")
                    navigate_after(
                        f"Rejected suggestion for record {row}. Value retained."
                    )
        with st.form(
            f"manual_{row}_{w.current.columns.get_loc(field)}_{w.revision}",
            border=False,
        ):
            replacement = st.text_input(
                "Verified replacement",
                max_chars=1024,
                placeholder="Enter a value from a trusted source",
            )
            if st.form_submit_button(
                "Save correction", type="secondary" if suggestion else "primary"
            ):
                try:
                    w.review(row, field, "Manual", replacement)
                    navigate_after(
                        f"Updated record {row} and revalidated the catalogue."
                    )
                except ValueError as error:
                    st.error(str(error))
        if st.button("Mark field reviewed", icon=":material/done_all:"):
            w.review(row, field, "Reviewed")
            navigate_after(
                "Field marked reviewed. Flagged values still count in the report."
            )
        table(
            pd.DataFrame(
                comparison, columns=["Field", "Original", "Current", "Suggested"]
            ),
            "Original and working values for the selected record",
            460,
        )
        table(issues, "All unresolved findings for this record", 250)
        title("Record history")
        table(
            w.supplier_log(w.audit[w.audit.row == row]),
            "Recorded actions on this record",
            220,
        )
    if not w.audit.empty:
        with st.expander("All review and cleaning events"):
            table(
                w.supplier_log(w.audit.iloc[::-1].head(1000)),
                "Latest 1,000 decisions and changes",
            )
