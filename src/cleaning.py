"""Preview deterministic transformations with one audit entry per operation."""

import math

import pandas as pd

from .schema import AUDIT_COLUMNS, EXPECTED_COLUMNS, SUPPORTED_CURRENCIES, UNIT_MAP
from .values import (
    ambiguous_comma,
    canonical_category,
    canonical_stock,
    display_value,
    is_missing,
    parse_number,
    parse_price,
    product_identifier,
    values_equal,
)


def clean_dataset(
    original: pd.DataFrame,
    options: dict,
    *,
    mapped_only=False,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Apply deterministic corrections to a copy.

    No rows are removed.
    Missing business information is not invented.
    Ambiguous and invalid values are preserved.
    Every modified cell is recorded in the audit log.
    """
    original = original.reset_index(drop=True)
    result = original.copy(deep=True).astype(object)
    audit = []

    def change(row, column, new_value, operation):
        if mapped_only and column not in EXPECTED_COLUMNS:
            return
        old_value = result.at[row, column]

        if values_equal(old_value, new_value):
            return

        audit.append(
            {
                "row": row + 1,
                "product_id": product_identifier(original, row),
                "column": column,
                "original_value": display_value(old_value),
                "corrected_value": display_value(new_value),
                "operation": operation,
            }
        )

        result.at[row, column] = new_value

    # Normalize missing representations.
    if options.get("missing"):
        for column in result.columns:
            for row, value in result[column].items():
                if isinstance(value, str) and is_missing(value):
                    if column == "product_id" and value.strip():
                        # Codes like NA or NULL may be real identifiers.
                        continue
                    change(
                        row,
                        column,
                        None,
                        "Normalize missing value",
                    )

    # Remove surrounding whitespace without changing meaningful case.
    if options.get("whitespace"):
        for column in result.columns:
            for row, value in result[column].items():
                if isinstance(value, str) and not is_missing(value):
                    change(
                        row,
                        column,
                        value.strip(),
                        "Trim surrounding whitespace",
                    )

    for field in ("brand", "category"):
        pair = options.get(field + "_alias")
        if pair and field in result:
            source, replacement = pair
            for row, value in result[field].items():
                if isinstance(value, str) and value == source:
                    change(
                        row, field, replacement, "Apply confirmed " + field + " alias"
                    )

    if options.get("categories") and "category" in result.columns:
        for row, value in result["category"].items():
            canonical = canonical_category(value)

            if canonical is not None:
                change(
                    row,
                    "category",
                    canonical,
                    "Standardize recognized category",
                )

    if options.get("currencies") and "currency" in result.columns:
        for row, value in result["currency"].items():
            if not is_missing(value):
                canonical = str(value).strip().upper()

                if canonical in SUPPORTED_CURRENCIES:
                    change(
                        row,
                        "currency",
                        canonical,
                        "Normalize currency code",
                    )

    if options.get("prices") and "price" in result.columns:
        for row, value in result["price"].items():
            currency = (
                result.at[row, "currency"] if "currency" in result.columns else None
            )

            if mapped_only and ambiguous_comma(value):
                continue
            parsed, _error = parse_price(value, currency)

            if parsed is not None and parsed >= 0:
                change(
                    row,
                    "price",
                    parsed,
                    "Parse valid price",
                )

    if options.get("quantities") and "quantity" in result.columns:
        for row, value in result["quantity"].items():
            if mapped_only and ambiguous_comma(value):
                continue
            number = parse_number(value)

            if number is not None and number >= 0 and number.is_integer():
                change(
                    row,
                    "quantity",
                    int(number),
                    "Convert valid quantity",
                )

    if options.get("units") and {"weight", "unit"}.issubset(result.columns):
        for row in result.index:
            weight = result.at[row, "weight"]
            unit = result.at[row, "unit"]

            if is_missing(weight) or is_missing(unit):
                continue

            if mapped_only and ambiguous_comma(weight):
                continue
            parsed_weight = parse_number(weight)
            unit_key = str(unit).strip().casefold()

            if parsed_weight is None or parsed_weight < 0 or unit_key not in UNIT_MAP:
                continue

            canonical_unit, factor = UNIT_MAP[unit_key]

            # Round only computed measurements to Excel's 15 significant
            # digits. Binary float tails otherwise fail strict CSV parsing.
            converted = (
                float(f"{parsed_weight * factor:.15g}")
                if factor != 1
                else parsed_weight
            )

            if not math.isfinite(converted) or (converted == 0 and parsed_weight != 0):
                continue

            # Preserve the original measurement in the audit.
            # A single unit conversion updates both paired fields.
            change(
                row,
                "weight",
                converted,
                "Convert mass measurement to kilograms",
            )

            change(
                row,
                "unit",
                canonical_unit,
                "Standardize mass unit",
            )

    if options.get("stock") and "stock_status" in result.columns:
        for row, value in result["stock_status"].items():
            canonical = canonical_stock(value)

            if canonical is not None:
                change(
                    row,
                    "stock_status",
                    canonical,
                    "Standardize recognized stock status",
                )

    audit_df = pd.DataFrame(audit, columns=AUDIT_COLUMNS)

    assert len(result) == len(original), "Cleaning must preserve the number of records."

    assert list(result.columns) == list(original.columns), (
        "Cleaning must preserve the normalized schema."
    )

    return result, audit_df


def count_modified_records(original, cleaned):
    count = 0

    for row in original.index:
        if any(
            not values_equal(
                original.at[row, column],
                cleaned.at[row, column],
            )
            for column in original.columns
        ):
            count += 1

    return count
