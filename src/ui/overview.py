"""Catalogue overview and drill-down into validation evidence."""

from html import escape

import pandas as pd
import streamlit as st

from src.reporting import create_score_table, spreadsheet_safe_frame
from src.values import format_score

from .common import download, icon, label, link, metrics, table, title


def dimensions(report):
    title("Quality dimensions", "Score out of 100")
    parts = []
    for name, score in report["scores"].items():
        hint = f"{report['failures'][name]:,} failed of {report['opportunities'][name]:,} checks"
        parts.append(
            f'<div title="{hint}"><div class="dimension">{name}<strong>{format_score(score)}</strong></div>'
            f'<div class="track"><div style="width:{score or 0}%"></div></div></div>'
        )
    st.html('<div class="dimensions">' + "".join(parts) + "</div>")


def severity(report):
    title("Issues by severity", "All findings")
    total = report["issue_count"]
    if not total:
        st.success("No issues detected by these rules.")
        return
    colors = ["#d65760", "#eba63e", "#6491cc"]
    counts = [report[k + "_count"] for k in ("error", "warning", "info")]
    labels = ["Errors", "Warnings", "Info"]
    data = pd.DataFrame({"Severity": labels, "Issues": counts})
    with st.container(horizontal=True, vertical_alignment="center", gap="small"):
        with st.container(width="stretch"):
            st.echarts_chart(
                {
                    "animation": False,
                    "color": colors,
                    "dataset": {"source": data},
                    "tooltip": {
                        "trigger": "item",
                        "confine": True,
                        "formatter": "{b} · {c} ({d}%)",
                    },
                    "title": {
                        "text": f"{total:,}",
                        "subtext": "Issue" if total == 1 else "Issues",
                        "left": "center",
                        "top": "center",
                        "itemGap": 4,
                        "textStyle": {
                            "fontSize": 22,
                            "color": "#162438",
                            "fontWeight": 650,
                        },
                        "subtextStyle": {"color": "#59697d", "fontSize": 12},
                    },
                    "series": [
                        {
                            "type": "pie",
                            "radius": ["65%", "87%"],
                            "label": {"show": False},
                            "itemStyle": {
                                "borderRadius": 3,
                                "borderWidth": 3,
                                "borderColor": "#fff",
                            },
                            "encode": {"itemName": "Severity", "value": "Issues"},
                        }
                    ],
                },
                alt=", ".join(f"{n} {s}" for s, n in zip(labels, counts)),
                height=200,
                theme=None,
            )
        with st.container(width="stretch"):
            rows = [
                f'<div><i style="background:{color}"></i>{name}<strong>{n:,}</strong><small>{n / total:.1%}</small></div>'
                for color, name, n in zip(colors, labels, counts)
            ]
            st.html('<div class="legend">' + "".join(rows) + "</div>")


def ranking(series, rules=False):
    counts = series.value_counts().head(5)
    if counts.empty:
        st.caption("No issues found.")
        return
    parts = []
    for name, n in counts.items():
        text = label(name) if rules else name
        bar = (
            f'<div class="track"><div style="width:{n / counts.max() * 100}%"></div></div>'
            if not rules
            else ""
        )
        parts.append(
            f'<div class="line"><span>{escape(text)}</span>{bar}<strong>{n:,}</strong></div>'
        )
    st.html("<div>" + "".join(parts) + "</div>")


def overview(w):
    r = w.report
    f = r["findings"]
    delta = (r["overall"] - w.before["overall"]) if r["overall"] is not None else None
    detail = (
        f"{delta:+.2f} pts from original"
        if w.modified and delta is not None
        else "No recognized fields"
        if r["overall"] is None
        else "Mean dimension score"
    )
    metrics(
        [
            (
                "Quality score",
                format_score(r["overall"]) + "<span> / 100</span>",
                detail,
                "shield-check",
                "teal",
            ),
            (
                "Total records",
                f"{r['rows']:,}",
                f"{r['columns']} catalogue columns",
                "database",
                "blue",
            ),
            (
                "Issues detected",
                f"{len(f):,}",
                f"{r['error_count']:,} error{'s' if r['error_count'] != 1 else ''} · {r['warning_count']:,} warning{'s' if r['warning_count'] != 1 else ''}",
                "alert-triangle",
                "orange",
            ),
            (
                "Needs review",
                f"{r['review_rows']:,}",
                f"{r['review_rows'] / r['rows']:.1%} of records",
                "inbox",
                "rose",
            ),
        ]
    )
    a, b = st.columns([1, 1.08])
    with a.container(key="panel_dimensions", height="stretch"):
        dimensions(r)
    with b.container(key="panel_severity", height="stretch"):
        severity(r)
    a, b = st.columns([1, 1.08])
    with a.container(key="panel_fields", height="stretch"):
        title("Most affected columns", "Issues")
        ranking(f.loc[f.column.ne("*"), "column"])
    with b.container(key="panel_rules", height="stretch"):
        title("Frequent issues", "Occurrences")
        ranking(f.rule, True)
    if r["missing_required"]:
        action = "Map the missing required fields in Data Explorer before interpreting scores."
    elif r["review_rows"] and not w.modified:
        action = "Start in Cleaning Studio to preview standardization. Review unresolved records individually."
    elif r["review_rows"]:
        action = f"Check the {r['review_rows']:,} flagged records in Review Queue before exporting."
    else:
        action = (
            "Inspect any informational findings, then export your catalogue and report."
        )
    st.html(f'<div class="recommend">{icon("bulb")}{action}</div>')
    with st.container(horizontal=True):
        link("View quality report", "Quality Report", "analytics")
        link("Inspect records", "Data Explorer", "table_view")


def quality(w):
    version = st.segmented_control(
        "Assessment",
        ["Current", "Original"],
        default="Current",
        label_visibility="collapsed",
    )
    r = w.before if version == "Original" else w.report
    with st.container(key="panel_score"):
        title("Scoring evidence", f"{format_score(r['overall'])} / 100")
        rows = []
        for name, score in r["scores"].items():
            total = r["opportunities"][name]
            failed = r["failures"][name]
            rows.append([name, format_score(score), total, total - failed, failed])
        table(
            pd.DataFrame(
                rows, columns=["Dimension", "Score", "Checks", "Passed", "Failed"]
            ),
            "Failures and applicable checks for each quality dimension",
        )
        with st.expander("How Forma calculates the score"):
            st.markdown("""Each dimension scores **100 × (1 − failures ÷ applicable checks)**. The overall score is the mean of available dimensions. A fully unrecognized schema has no overall score.

- **Completeness** counts every supplied cell and one failure per row for each absent required field.
- **Validity** checks populated fields against catalogue conventions. Price parsing and non-negativity are separate checks.
- **Uniqueness** checks every row and each populated ID. All members of duplicate groups fail.
- **Consistency** checks whitespace on populated cells, standard formats on recognized values and stock against valid quantities.

Informational findings have no score penalty. A record may have several findings. Missing cells skip value checks, so denominators can change. Compare like schemas and inspect the review rate alongside the score.""")
            table(
                create_score_table(w.before, w.report).round(3),
                "Original and current checks, failures and percentage point changes",
            )
    with st.container(key="panel_findings"):
        title("Validation rules", f"{r['issue_count']:,} findings")
        a, b, c = st.columns(3)
        f = r["findings"]
        for container, field in zip([a, b, c], ["severity", "dimension", "rule"]):
            values = container.multiselect(
                label(field),
                sorted(r["findings"][field].unique()),
                format_func=label if field == "rule" else str,
                key="quality_" + field,
            )
            if values:
                f = f[f[field].isin(values)]
        if f.empty:
            st.info("No matching findings.")
        else:
            grouped = (
                f.groupby(["severity", "rule", "dimension"], sort=False)
                .agg(
                    Findings=("rule", "size"),
                    Records=("row", "nunique"),
                    Example=("message", "first"),
                )
                .reset_index()
            )
            grouped.loc[grouped.rule == "missing_required_column", "Records"] = r[
                "rows"
            ]
            grouped["rule"] = grouped.rule.map(label)
            table(
                grouped.rename(
                    columns={
                        "severity": "Severity",
                        "rule": "Rule",
                        "dimension": "Dimension",
                    }
                ),
                "Affected records and an example for each triggered rule",
            )
            st.caption(
                "Absent columns generate one finding per field and affect every row. The detailed view shows up to 1,000 matches."
            )
            table(f.head(1000), "Record-level rule messages with source row and column")
            download("Download filtered findings", f, "findings.csv")
    with st.expander("Column health and missing values", on_change="rerun") as details:
        if not details.open:
            return
        profile = r["column_stats"].nlargest(10, "Missing")
        if profile["Missing"].sum():
            st.echarts_chart(
                {
                    "animation": False,
                    "tooltip": {
                        "trigger": "axis",
                        "confine": True,
                        "renderMode": "richText",
                    },
                    "grid": {"left": 110, "right": 48, "top": 10, "bottom": 30},
                    "dataset": {
                        "source": spreadsheet_safe_frame(profile[["Column", "Missing"]])
                    },
                    "xAxis": {"type": "value", "minInterval": 1},
                    "yAxis": {
                        "type": "category",
                        "inverse": True,
                        "axisLabel": {"width": 95, "overflow": "truncate"},
                    },
                    "series": [
                        {
                            "type": "bar",
                            "encode": {"x": "Missing", "y": "Column"},
                            "color": "#087768",
                            "label": {"show": True, "position": "right"},
                            "barMaxWidth": 15,
                        }
                    ],
                },
                height=300,
                alt=f"The largest number of missing cells in a column is {profile['Missing'].max():,}.",
            )
        table(r["column_stats"], "Counts of gaps and issues for each column")
