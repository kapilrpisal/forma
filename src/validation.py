"""Evaluate catalogue rules and profile each source column."""

import re
from collections import Counter

import pandas as pd

from .schema import (
    DIMENSIONS,
    EXPECTED_COLUMNS,
    FINDING_COLUMNS,
    PRODUCT_ID_PATTERN,
    REQUIRED_FIELDS,
    SUPPORTED_CURRENCIES,
    UNIT_MAP,
)
from .scoring import calculate_scores
from .values import (
    canonical_category,
    canonical_stock,
    display_value,
    is_missing,
    parse_number,
    parse_price,
)


def assess_quality(df: pd.DataFrame) -> dict:
    """
    Assess four quality dimensions using rule-level opportunities.

    Dimension score:
        100 * (1 - failed_checks / applicable_checks)

    Overall score:
        Weighted mean of available dimensions.

    A missing value fails completeness. Value-specific validity
    and consistency rules skip missing values to avoid automatic
    double-counting across unrelated checks.

    Missing required columns are counted as failed completeness
    opportunities for each row.

    Statistical outliers are informational and do not reduce
    the score.

    Duplicate checks flag every member of a duplicate group.
    """
    df = df.reset_index(drop=True)
    identifiers = (
        df["product_id"].map(lambda x: "" if is_missing(x) else str(x)).tolist()
        if "product_id" in df
        else [""] * len(df)
    )

    findings = []

    opportunities = Counter({dimension: 0 for dimension in DIMENSIONS})

    failures = Counter({dimension: 0 for dimension in DIMENSIONS})

    def add_finding(
        row,
        column,
        dimension,
        severity,
        rule,
        value,
        message,
    ):
        findings.append(
            {
                "row": row + 1 if row is not None else None,
                "product_id": (identifiers[row] if row is not None else ""),
                "column": column,
                "dimension": dimension,
                "severity": severity,
                "rule": rule,
                "value": display_value(value),
                "message": message,
            }
        )

    def check(
        passed,
        row,
        column,
        dimension,
        severity,
        rule,
        value,
        message,
    ):
        opportunities[dimension] += 1

        if not passed:
            failures[dimension] += 1

            add_finding(
                row,
                column,
                dimension,
                severity,
                rule,
                value,
                message,
            )

    n_rows = len(df)

    missing_masks = {}

    # Completeness: every existing cell.
    for column in df.columns:
        mask = df[column].map(is_missing)
        missing_masks[column] = mask

        opportunities["Completeness"] += n_rows
        failures["Completeness"] += int(mask.sum())

        for row in df.index[mask]:
            severity = "Error" if column in REQUIRED_FIELDS else "Warning"

            add_finding(
                row,
                column,
                "Completeness",
                severity,
                "missing_value",
                df.at[row, column],
                "Value is missing and cannot be safely inferred.",
            )

    # Schema completeness.
    missing_required = [
        column for column in REQUIRED_FIELDS if column not in df.columns
    ]

    for column in missing_required:
        opportunities["Completeness"] += n_rows
        failures["Completeness"] += n_rows

        add_finding(
            None,
            column,
            "Completeness",
            "Error",
            "missing_required_column",
            None,
            f"Required catalogue column is absent. "
            f"{n_rows:,} expected values are unavailable.",
        )

    # Exact duplicate rows.
    if n_rows and len(df.columns):
        duplicate_mask = df.duplicated(keep=False)

        opportunities["Uniqueness"] += n_rows
        failures["Uniqueness"] += int(duplicate_mask.sum())

        for row in df.index[duplicate_mask]:
            add_finding(
                row,
                "*",
                "Uniqueness",
                "Warning",
                "duplicate_row",
                "Duplicate record",
                "Record belongs to an exact duplicate group. "
                "Review before removing anything.",
            )
    else:
        duplicate_mask = pd.Series(False, index=df.index)

    # Duplicate product identifiers.
    if "product_id" in df.columns:
        valid_id_mask = ~missing_masks["product_id"]

        ids = df["product_id"].map(
            lambda value: "" if is_missing(value) else str(value).strip()
        )

        duplicate_id_mask = ids.duplicated(keep=False) & valid_id_mask

        opportunities["Uniqueness"] += int(valid_id_mask.sum())
        failures["Uniqueness"] += int(duplicate_id_mask.sum())

        for row in df.index[duplicate_id_mask]:
            add_finding(
                row,
                "product_id",
                "Uniqueness",
                "Error",
                "duplicate_product_id",
                df.at[row, "product_id"],
                "Product identifier appears in multiple records. "
                "Resolve using supplier and product information.",
            )
    else:
        duplicate_id_mask = pd.Series(False, index=df.index)

    # Whitespace and textual missing representations.
    # Text placeholders are diagnostic. An empty CSV cell and an Excel
    # blank should have the same effect on the score as a native null.
    for column in df.columns:
        for row, value in df[column].items():
            if isinstance(value, str) and value and is_missing(value):
                add_finding(
                    row,
                    column,
                    "Consistency",
                    "Info",
                    "textual_missing_token",
                    value,
                    "A placeholder can be stored as a blank.",
                )
            elif isinstance(value, str) and not is_missing(value):
                check(
                    value == value.strip(),
                    row,
                    column,
                    "Consistency",
                    "Warning",
                    "surrounding_whitespace",
                    value,
                    "Remove leading or trailing whitespace.",
                )
            elif not is_missing(value):
                # A numeric cell has no surrounding whitespace. Keep this
                # opportunity stable when parsing CSV text into numbers.
                opportunities["Consistency"] += 1

    parsed_prices = {}
    parsed_quantities = {}

    # Field-specific rules.
    for row in df.index:
        if "product_id" in df.columns:
            value = df.at[row, "product_id"]

            if not is_missing(value):
                check(
                    bool(
                        re.fullmatch(
                            PRODUCT_ID_PATTERN,
                            str(value).strip(),
                        )
                    ),
                    row,
                    "product_id",
                    "Validity",
                    "Error",
                    "malformed_product_id",
                    value,
                    "Identifier does not match the configured "
                    "alphanumeric catalogue convention.",
                )

        for column in ["product_name", "brand", "supplier"]:
            if column in df.columns:
                value = df.at[row, column]

                if not is_missing(value):
                    check(
                        isinstance(value, str),
                        row,
                        column,
                        "Validity",
                        "Warning",
                        "unexpected_text_type",
                        value,
                        "Expected a textual field.",
                    )

        if "category" in df.columns:
            value = df.at[row, "category"]

            if not is_missing(value):
                canonical = canonical_category(value)

                check(
                    canonical is not None,
                    row,
                    "category",
                    "Validity",
                    "Warning",
                    "unknown_category",
                    value,
                    "Category is not in the configured taxonomy. "
                    "Requires human review.",
                )

                if canonical is not None:
                    check(
                        str(value) == canonical,
                        row,
                        "category",
                        "Consistency",
                        "Warning",
                        "nonstandard_category",
                        value,
                        f"Recognized category alias; canonical value is '{canonical}'.",
                    )

        currency = df.at[row, "currency"] if "currency" in df.columns else None

        if "currency" in df.columns and not is_missing(currency):
            canonical = str(currency).strip().upper()

            check(
                canonical in SUPPORTED_CURRENCIES,
                row,
                "currency",
                "Validity",
                "Error",
                "unsupported_currency",
                currency,
                "Currency code is not in the configured supported currency list.",
            )

            if canonical in SUPPORTED_CURRENCIES:
                check(
                    str(currency) == canonical,
                    row,
                    "currency",
                    "Consistency",
                    "Warning",
                    "nonstandard_currency",
                    currency,
                    f"Use the uppercase currency code {canonical}.",
                )

        if "price" in df.columns:
            value = df.at[row, "price"]

            if not is_missing(value):
                parsed, error = parse_price(value, currency)

                check(
                    parsed is not None,
                    row,
                    "price",
                    "Validity",
                    "Error",
                    "invalid_price_format",
                    value,
                    error or "Price cannot be parsed.",
                )

                if parsed is not None:
                    parsed_prices[row] = parsed

                    check(
                        parsed >= 0,
                        row,
                        "price",
                        "Validity",
                        "Error",
                        "negative_price",
                        value,
                        "Price must be non-negative.",
                    )

                    # Plain decimal strings are accepted as
                    # canonical because CSV files contain text.
                    plain = not isinstance(value, str) or bool(
                        re.fullmatch(
                            r"[+-]?\d+(?:\.\d+)?",
                            value.strip(),
                        )
                    )

                    check(
                        plain,
                        row,
                        "price",
                        "Consistency",
                        "Warning",
                        "formatted_price",
                        value,
                        "Price contains removable formatting.",
                    )

        if "quantity" in df.columns:
            value = df.at[row, "quantity"]

            if not is_missing(value):
                number = parse_number(value)

                valid = number is not None and number >= 0 and number.is_integer()

                check(
                    valid,
                    row,
                    "quantity",
                    "Validity",
                    "Error",
                    "invalid_quantity",
                    value,
                    "Quantity must be a finite non-negative integer.",
                )

                if valid:
                    parsed_quantities[row] = int(number)

        if "weight" in df.columns:
            value = df.at[row, "weight"]

            if not is_missing(value):
                number = parse_number(value)

                check(
                    number is not None and number >= 0,
                    row,
                    "weight",
                    "Validity",
                    "Error",
                    "invalid_weight",
                    value,
                    "Weight must be a finite non-negative number.",
                )

        if "unit" in df.columns:
            value = df.at[row, "unit"]

            if not is_missing(value):
                unit_key = str(value).strip().casefold()
                recognized = unit_key in UNIT_MAP

                check(
                    recognized,
                    row,
                    "unit",
                    "Validity",
                    "Warning",
                    "unsupported_weight_unit",
                    value,
                    "Unit is not a recognized mass measurement.",
                )

                if recognized:
                    check(
                        str(value) == "kg",
                        row,
                        "unit",
                        "Consistency",
                        "Warning",
                        "nonstandard_weight_unit",
                        value,
                        "Recognized mass unit can be standardized "
                        "to kilograms if the weight is valid.",
                    )

        if "stock_status" in df.columns:
            value = df.at[row, "stock_status"]

            if not is_missing(value):
                canonical = canonical_stock(value)

                check(
                    canonical is not None,
                    row,
                    "stock_status",
                    "Validity",
                    "Warning",
                    "unknown_stock_status",
                    value,
                    "Stock status is not recognized.",
                )

                if canonical is not None:
                    check(
                        str(value) == canonical,
                        row,
                        "stock_status",
                        "Consistency",
                        "Warning",
                        "nonstandard_stock_status",
                        value,
                        f"Canonical stock status is '{canonical}'.",
                    )

                    if row in parsed_quantities:
                        quantity = parsed_quantities[row]

                        conflict = (canonical == "In Stock" and quantity == 0) or (
                            canonical == "Out of Stock" and quantity > 0
                        )

                        check(
                            not conflict,
                            row,
                            "stock_status",
                            "Consistency",
                            "Warning",
                            "stock_quantity_conflict",
                            value,
                            "Stock status conflicts with quantity. "
                            "Neither value is automatically changed.",
                        )

    # Case variation in brands and suppliers.
    # Report only: capitalization may be commercially meaningful.
    for column in ["brand", "supplier"]:
        if column not in df.columns:
            continue

        groups = {}

        for row, value in df[column].items():
            if isinstance(value, str) and not is_missing(value):
                cleaned = value.strip()
                key = cleaned.casefold()

                groups.setdefault(key, []).append((row, cleaned))

        for members in groups.values():
            variants = {value for _, value in members}

            if len(variants) > 1:
                for row, value in members:
                    add_finding(
                        row,
                        column,
                        "Consistency",
                        "Info",
                        "capitalization_variation",
                        value,
                        "Multiple capitalization variants detected. "
                        "Verify official spelling before standardizing.",
                    )

    # Statistical price outliers within category/currency groups.
    # IQR is used only for groups with at least 20 valid prices.
    if {"price", "category", "currency"}.issubset(df.columns):
        price_records = []

        for row, price in parsed_prices.items():
            if price < 0:
                continue

            category = canonical_category(df.at[row, "category"])

            currency = str(df.at[row, "currency"]).strip().upper()

            if category is not None and currency in SUPPORTED_CURRENCIES:
                price_records.append(
                    {
                        "row": row,
                        "category": category,
                        "currency": currency,
                        "price": price,
                    }
                )

        if price_records:
            price_df = pd.DataFrame(price_records)

            for _, group in price_df.groupby(["category", "currency"]):
                if len(group) < 20:
                    continue

                q1 = group["price"].quantile(0.25)
                q3 = group["price"].quantile(0.75)
                iqr = q3 - q1

                if iqr <= 0:
                    continue

                lower = max(0, q1 - 3 * iqr)
                upper = q3 + 3 * iqr

                outliers = group[(group["price"] < lower) | (group["price"] > upper)]

                for item in outliers.itertuples(index=False):
                    add_finding(
                        int(item.row),
                        "price",
                        "Validity",
                        "Info",
                        "statistical_price_outlier",
                        item.price,
                        "Price lies outside the 3×IQR range "
                        "for its category and currency. "
                        "An outlier is not necessarily an error.",
                    )

    finding_df = pd.DataFrame(
        findings,
        columns=FINDING_COLUMNS,
    )

    if not finding_df.empty:
        severity_order = {
            "Error": 0,
            "Warning": 1,
            "Info": 2,
        }

        finding_df["_order"] = finding_df["severity"].map(severity_order)

        finding_df = (
            finding_df.sort_values(
                ["_order", "row", "column"],
                na_position="first",
                kind="stable",
            )
            .drop(columns="_order")
            .reset_index(drop=True)
        )

        finding_df["row"] = finding_df["row"].astype("Int64")

    scores, overall = calculate_scores(opportunities, failures)

    # Unknown schemas should not be interpreted as fully validated.
    recognized_columns = [column for column in EXPECTED_COLUMNS if column in df.columns]

    column_stats = profile(df, missing_masks, finding_df)
    actionable = finding_df[finding_df["severity"].isin(["Error", "Warning"])]

    return {
        "scores": scores,
        "overall": overall if recognized_columns else None,
        "opportunities": dict(opportunities),
        "failures": dict(failures),
        "findings": finding_df,
        "column_stats": pd.DataFrame(column_stats),
        "rows": n_rows,
        "columns": len(df.columns),
        "missing_values": sum(int(mask.sum()) for mask in missing_masks.values()),
        "duplicate_rows": int(duplicate_mask.sum()),
        "duplicate_ids": int(duplicate_id_mask.sum()),
        "issue_count": len(finding_df),
        "actionable_count": len(actionable),
        "error_count": int((finding_df["severity"] == "Error").sum()),
        "warning_count": int((finding_df["severity"] == "Warning").sum()),
        "info_count": int((finding_df["severity"] == "Info").sum()),
        "review_rows": int(actionable["row"].nunique()),
        "affected_rows": int(finding_df["row"].nunique()),
        "missing_required": missing_required,
        "recognized_columns": recognized_columns,
    }


def profile(df, missing_masks, finding_df):
    n_rows = len(df)
    column_stats = []

    for column in df.columns:
        missing = int(missing_masks[column].sum())

        column_findings = finding_df[finding_df["column"] == column]

        column_stats.append(
            {
                "Column": column,
                "Types": ", ".join(
                    sorted({type(x).__name__ for x in df[column] if not is_missing(x)})
                )
                or "Empty",
                "Missing": missing,
                "Missing (%)": round(100 * missing / n_rows, 2) if n_rows else None,
                "Completeness (%)": (
                    round(100 * (1 - missing / n_rows), 2) if n_rows else None
                ),
                "Unique non-missing": int(
                    df.loc[~missing_masks[column], column].nunique(dropna=True)
                ),
                "Errors": int((column_findings["severity"] == "Error").sum()),
                "Warnings": int((column_findings["severity"] == "Warning").sum()),
                "Informational": int((column_findings["severity"] == "Info").sum()),
            }
        )

    return column_stats
