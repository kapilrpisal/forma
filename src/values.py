"""Pure, conservative parsers shared by validation and cleaning."""

import math
import re
from datetime import UTC, datetime
from decimal import Decimal

import numpy as np
import pandas as pd

from .schema import (
    CATEGORY_MAP,
    COLUMN_ALIASES,
    CURRENCY_SYMBOLS,
    EXPECTED_COLUMNS,
    MISSING_TOKENS,
    STOCK_MAP,
    SUPPORTED_CURRENCIES,
)


def is_missing(value) -> bool:
    """Recognize actual nulls and common textual missing tokens."""
    if value is None:
        return True

    try:
        if bool(pd.isna(value)):
            return True
    except (TypeError, ValueError):
        pass

    return isinstance(value, str) and value.strip().casefold() in MISSING_TOKENS


def is_actual_null(value) -> bool:
    """Recognize actual nulls without interpreting textual tokens."""
    if value is None:
        return True

    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


def display_value(value) -> str:
    if is_actual_null(value):
        return "<NULL>"
    return str(value)


def values_equal(a, b) -> bool:
    """Compare values while distinguishing textual and numeric types."""
    if is_actual_null(a) and is_actual_null(b):
        return True

    if is_actual_null(a) or is_actual_null(b):
        return False

    if isinstance(a, str) != isinstance(b, str):
        return False

    try:
        return bool(a == b)
    except (TypeError, ValueError):
        return False


def normalize_column_name(name) -> str:
    text = str(name).strip().lower()
    text = re.sub(r"[^\w]+", "_", text)
    text = text.strip("_")
    return COLUMN_ALIASES.get(text, text if text in EXPECTED_COLUMNS else str(name))


def normalize_headers(df: pd.DataFrame):
    """
    Normalize headers without discarding columns.

    Collisions are preserved with unique suffixes and reported.
    """
    result = df.copy(deep=True)
    used = set()
    normalized = []
    mappings = []
    collisions = []

    for original in result.columns:
        base = normalize_column_name(original)
        candidate = base
        suffix = 2

        while candidate in used:
            candidate = f"{base}__{suffix}"
            suffix += 1

        if candidate != base:
            collisions.append(
                f"Column '{original}' maps to '{base}', which already "
                f"exists. Preserved separately as '{candidate}'."
            )

        used.add(candidate)
        normalized.append(candidate)

        mappings.append(
            {
                "original_column": str(original),
                "normalized_column": candidate,
            }
        )

    result.columns = normalized
    result = result.reset_index(drop=True)

    return result, pd.DataFrame(mappings), collisions


def ambiguous_comma(value):
    """A single comma can be a decimal point or a thousands separator."""
    return isinstance(value, str) and value.count(",") == 1 and "." not in value


def parse_number(value):
    """
    Parse an unambiguous finite numeric value.

    Accepts standard decimal notation and correctly grouped
    comma thousands separators. Rejects ambiguous formats.
    """
    if is_missing(value) or isinstance(value, (bool, np.bool_)):
        return None

    if isinstance(value, (int, float, np.integer, np.floating)):
        if (
            isinstance(value, (int, np.integer))
            and abs(int(value)) > 999_999_999_999_999
        ):
            return None
        number = float(value)
        return number if math.isfinite(number) else None

    text = str(value).strip()

    pattern = (
        r"[+-]?"
        r"(?:\d{1,3}(?:,\d{3})+|\d+)"
        r"(?:\.\d+)?"
    )

    if not re.fullmatch(pattern, text):
        return None

    try:
        literal = text.replace(",", "")
        number = float(literal)
        if (
            Decimal(literal) != Decimal(str(number))
            or len(Decimal(literal).normalize().as_tuple().digits) > 15
        ):
            return None
        return number if math.isfinite(number) else None
    except (ValueError, OverflowError):
        return None


def parse_price(value, currency=None):
    """
    Parse prices without converting currencies.

    A bare dollar sign is accepted only when a compatible
    explicit currency code is already present.

    Explicit currency symbols/codes must agree with the
    existing currency field. Conflicts remain unresolved.
    """
    if is_missing(value):
        return None, "Missing price"

    if isinstance(value, (int, float, np.integer, np.floating)):
        number = parse_number(value)
        return number, None if number is not None else "Invalid number"

    text = str(value).strip()
    currency_code = str(currency).strip().upper() if not is_missing(currency) else None

    detected_currency = None

    prefix_match = re.match(
        r"^([A-Za-z]{3})\s+(.*)$",
        text,
    )

    if prefix_match:
        candidate = prefix_match.group(1).upper()

        if candidate not in SUPPORTED_CURRENCIES:
            return None, "Unrecognized currency prefix"

        detected_currency = candidate
        text = prefix_match.group(2).strip()

    suffix_match = re.match(
        r"^(.*?)\s+([A-Za-z]{3})$",
        text,
    )

    if suffix_match:
        candidate = suffix_match.group(2).upper()

        if candidate not in SUPPORTED_CURRENCIES:
            return None, "Unrecognized currency suffix"

        if detected_currency and detected_currency != candidate:
            return None, "Conflicting currency indicators"

        detected_currency = candidate
        text = suffix_match.group(1).strip()

    for symbol in sorted(CURRENCY_SYMBOLS, key=len, reverse=True):
        if text.startswith(symbol):
            candidate = CURRENCY_SYMBOLS[symbol]

            if detected_currency and detected_currency != candidate:
                return None, "Conflicting currency indicators"

            detected_currency = candidate
            text = text[len(symbol) :].strip()
            break

    if text.startswith("$"):
        if currency_code not in {"CAD", "USD", "AUD", "NZD", "SGD", "HKD", "MXN"}:
            return None, "Ambiguous dollar currency"

        if detected_currency and detected_currency != currency_code:
            return None, "Conflicting currency indicators"

        detected_currency = currency_code
        text = text[1:].strip()

    if detected_currency:
        if not currency_code:
            return None, "Currency indicator present but currency field missing"

        if detected_currency != currency_code:
            return None, "Price currency conflicts with currency field"

    number = parse_number(text)

    if number is None:
        return None, "Unrecognized or ambiguous price format"

    return number, None


def canonical_category(value):
    if is_missing(value):
        return None

    key = re.sub(r"\s+", " ", str(value).strip().casefold())
    return CATEGORY_MAP.get(key)


def canonical_stock(value):
    if is_missing(value):
        return None

    key = re.sub(r"\s+", " ", str(value).strip().casefold())
    return STOCK_MAP.get(key)


def product_identifier(df, row):
    if "product_id" not in df.columns:
        return ""

    value = df.at[row, "product_id"]
    return "" if is_missing(value) else display_value(value)


def utc_timestamp():
    return datetime.now(UTC).isoformat(timespec="seconds")


def format_score(value):
    return "N/A" if value is None else f"{value:.1f}"
