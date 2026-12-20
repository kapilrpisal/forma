"""Generate spreadsheet-safe downloads in memory."""

import csv
import io
import re
from decimal import Decimal

import pandas as pd

from .schema import DIMENSIONS
from .values import format_score, utc_timestamp


def spreadsheet_safe_value(value):
    """
    Protect textual values from spreadsheet formula injection.

    Numeric values remain numeric. Potentially executable text
    is prefixed with an apostrophe.

    Export escaping does not modify the in-memory dataset.
    """
    if not isinstance(value, str):
        return value

    stripped = re.sub(r"^[\s\ufeff\u200b]+", "", value)
    if re.fullmatch(r"-[0-9]+(?:\.[0-9]+)?", value):
        return value

    dangerous = stripped.startswith(
        ("=", "+", "-", "@", "＝", "＋", "－", "＠")
    ) or value.startswith(("\t", "\r", "\n"))

    if dangerous:
        return "'" + value

    return value


def spreadsheet_safe_frame(df):
    result = df.copy(deep=True)

    names = []
    for column in result.columns:
        name = spreadsheet_safe_value(str(column))
        while name in names:
            name = "'" + name
        names.append(name)
    result.columns = names

    for position in range(len(result.columns)):
        series = result.iloc[:, position].map(spreadsheet_safe_value)

        result.isetitem(position, series)

    return result


def csv_bytes(df):
    """Use fixed notation for small measurements and quote every cell."""

    def literal(value):
        if pd.isna(value):
            return ""
        if isinstance(value, float):
            return format(Decimal(str(value)), "f")
        return spreadsheet_safe_value(value)

    stream = io.StringIO(newline="")
    writer = csv.writer(stream, quoting=csv.QUOTE_ALL)
    writer.writerow(spreadsheet_safe_frame(df.head(0)).columns)
    for row in df.itertuples(index=False, name=None):
        writer.writerow(map(literal, row))
    return stream.getvalue().encode("utf-8-sig")


def create_score_table(before, after):
    rows = []

    for dimension in DIMENSIONS:
        initial = before["scores"][dimension]
        final = after["scores"][dimension]

        rows.append(
            {
                "Dimension": dimension,
                "Original score": initial,
                "Current score": final,
                "Change (pp)": (
                    round(final - initial, 4)
                    if initial is not None and final is not None
                    else None
                ),
                "Original checks": before["opportunities"][dimension],
                "Original failures": before["failures"][dimension],
                "Current checks": after["opportunities"][dimension],
                "Current failures": after["failures"][dimension],
            }
        )

    return pd.DataFrame(rows)


def create_summary_table(before, after, comparison, modified):
    return pd.DataFrame(
        [
            {
                "Metric": "Overall quality score",
                "Original": before["overall"],
                "Current": after["overall"],
            },
            {
                "Metric": "Records",
                "Original": before["rows"],
                "Current": after["rows"],
            },
            {
                "Metric": "Columns",
                "Original": before["columns"],
                "Current": after["columns"],
            },
            {
                "Metric": "Total findings",
                "Original": before["issue_count"],
                "Current": after["issue_count"],
            },
            {
                "Metric": "Actionable findings",
                "Original": before["actionable_count"],
                "Current": after["actionable_count"],
            },
            {
                "Metric": "Missing values",
                "Original": before["missing_values"],
                "Current": after["missing_values"],
            },
            {
                "Metric": "Duplicate-group records",
                "Original": before["duplicate_rows"],
                "Current": after["duplicate_rows"],
            },
            {
                "Metric": "Duplicate-ID records",
                "Original": before["duplicate_ids"],
                "Current": after["duplicate_ids"],
            },
            {
                "Metric": "Records requiring review",
                "Original": before["review_rows"],
                "Current": after["review_rows"],
            },
            {
                "Metric": "Resolved findings",
                "Original": 0,
                "Current": comparison["resolved"],
            },
            {
                "Metric": "New findings",
                "Original": 0,
                "Current": comparison["new"],
            },
            {
                "Metric": "Modified records",
                "Original": 0,
                "Current": modified,
            },
        ]
    )


def create_text_report(
    dataset_name,
    before,
    after,
    comparison,
    modified,
):
    lines = [
        "# Forma — Data Quality Report",
        "",
        f"Dataset: {re.sub(r'[^\w .-]', '_', dataset_name)}",
        f"Generated: {utc_timestamp()}",
        "",
        "## Executive summary",
        "",
        f"- Records: {after['rows']:,}",
        f"- Columns: {after['columns']:,}",
        f"- Original score: {format_score(before['overall'])}",
        f"- Current score: {format_score(after['overall'])}",
        f"- Original findings: {before['issue_count']:,}",
        f"- Remaining findings: {after['issue_count']:,}",
        f"- Resolved findings: {comparison['resolved']:,}",
        f"- New findings: {comparison['new']:,}",
        f"- Modified records: {modified:,}",
        f"- Records requiring review: {after['review_rows']:,}",
        f"- Remaining errors: {after['error_count']:,}",
        f"- Remaining warnings: {after['warning_count']:,}",
        f"- Informational findings: {after['info_count']:,}",
        "",
        "## Quality dimensions",
        "",
    ]

    for dimension in DIMENSIONS:
        lines.extend(
            [
                f"### {dimension}",
                f"- Original: {format_score(before['scores'][dimension])}",
                f"- Current: {format_score(after['scores'][dimension])}",
                f"- Applicable checks: {after['opportunities'][dimension]:,}",
                f"- Failed checks: {after['failures'][dimension]:,}",
                "",
            ]
        )

    lines.extend(
        [
            "## Methodology",
            "",
            "Each dimension equals 100 × (1 − failed checks / applicable checks).",
            "",
            (
                "Available dimensions receive equal weight. "
                "Unavailable dimensions are excluded."
            ),
            "",
            (
                "Each enabled rule contributes at most one check per applicable row. "
                "Blank inputs skip ordinary checks. Required checks include blanks. "
                "Disabled rules and non-matching triggers are excluded. All severities count."
                if "coverage" in after
                else "Missing required columns count for every row. Statistical outliers do not affect scores."
            ),
            (
                "The score measures compliance with configured rules, "
                "not independently verified real-world correctness."
            ),
            "",
            "## Remaining findings",
            "",
        ]
    )

    if after["findings"].empty:
        lines.append("No findings under the configured rules.")
    else:
        counts = (
            after["findings"]
            .groupby(["severity", "rule"])
            .size()
            .sort_values(ascending=False)
        )

        for (severity, rule), count in counts.items():
            safe_name = re.sub(r"[^\w .-]", "_", rule)
            lines.append(f"- {severity}: {safe_name} — {count:,}")

    lines.extend(
        [
            "",
            "## Limitations and safeguards",
            "",
            "- No records were automatically deleted.",
            "- Missing business information was not invented.",
            "- No currency exchange rates were applied.",
            "- Ambiguous values were preserved.",
            "- Category and identifier rules are configurable assumptions.",
            "- The score does not establish factual product accuracy.",
            "- XLSX uses literal text cells for formula-like strings.",
            "- CSV escaping may add a leading apostrophe.",
            "- Import the Cleaned Data sheet for the current catalogue.",
            "- The original imported values are preserved in session state.",
            "- Processing takes place on the Streamlit server.",
            "",
            "Forma is an AI-assisted educational portfolio project.",
        ]
    )

    return "\n".join(lines).encode("utf-8")


def create_excel_workbook(
    raw, original, cleaned, before, after, audit, header_mapping, comparison, modified
) -> bytes:
    """Build a workbook without temporary files, formula parsing or hyperlink inference."""
    sheets = {
        "Cleaned Data": cleaned,
        "Summary": create_summary_table(before, after, comparison, modified),
        "Quality Dimensions": create_score_table(before, after),
        "Original Normalized": original,
        "Original Uploaded": raw,
        "Unresolved Findings": after["findings"],
        "Original Findings": before["findings"],
        "Transformation Audit": audit,
        "Column Quality": after["column_stats"],
        "Header Mapping": header_mapping,
    }
    if "coverage" in after:
        sheets["Rule Coverage"] = after["coverage"]
    return workbook_bytes(sheets)


def workbook_bytes(sheets: dict[str, pd.DataFrame]) -> bytes:
    """Use literal text cells even for headers, URLs and formula-like values."""
    import xlsxwriter

    if sum(frame.size for frame in sheets.values()) > 850_000:
        raise ValueError(
            "This report is too large for a combined workbook. Use separate exports."
        )
    output = io.BytesIO()
    with xlsxwriter.Workbook(
        output,
        {"in_memory": True, "strings_to_formulas": False, "strings_to_urls": False},
    ) as workbook:
        heading = workbook.add_format(
            {
                "bold": True,
                "font_color": "white",
                "bg_color": "#214046",
                "valign": "vcenter",
            }
        )
        blank = workbook.add_format({})
        for title, frame in sheets.items():
            sheet = workbook.add_worksheet(title)
            sheet.freeze_panes(1, 0)
            sheet.autofilter(0, 0, len(frame), len(frame.columns) - 1)
            sheet.set_row(0, 24)
            for col, label in enumerate(frame):
                sheet.write_string(0, col, str(label), heading)
                width = max(
                    [len(str(label)) + 5]
                    + [len(str(x)) + 2 for x in frame[label].head(60)]
                )
                sheet.set_column(col, col, min(58, max(14, width)))
            for idx, row in enumerate(frame.itertuples(index=False, name=None), 1):
                for col, x in enumerate(row):
                    if pd.isna(x) or x == "":
                        sheet.write_blank(idx, col, None, blank)
                    elif isinstance(x, str):
                        sheet.write_string(idx, col, x)
                    elif isinstance(x, int) and abs(x) > 999_999_999_999_999:
                        sheet.write_string(idx, col, str(x))
                    elif isinstance(x, (float, int, bool)):
                        sheet.write(idx, col, x)
                    else:
                        sheet.write_string(idx, col, str(x))
    return output.getvalue()
