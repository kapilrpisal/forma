"""Bounded file decoding and explicit, lossless column assignment."""

import csv
import io
import math
import re
import warnings
from zipfile import ZipFile

import pandas as pd
from openpyxl import load_workbook

from .schema import (
    EXPECTED_COLUMNS,
    MAX_CELLS,
    MAX_COLUMNS,
    MAX_LENGTH,
    MAX_ROWS,
    MAX_UPLOAD_MB,
)
from .values import normalize_column_name, normalize_headers


class UploadError(ValueError):
    """Safe for display. Never include file contents in an exception."""


def check_cell(value):
    if isinstance(value, float) and not math.isfinite(value):
        raise UploadError(
            "Replace infinite numeric values with finite numbers or text."
        )
    if isinstance(value, str) and (
        len(value) > MAX_LENGTH
        or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]", value)
    ):
        raise UploadError(
            f"Remove control characters and limit each value to {MAX_LENGTH} characters."
        )
    return value


def _size(data: bytes):
    if not data or len(data) > MAX_UPLOAD_MB * 1024**2:
        raise UploadError(f"Choose a non-empty file up to {MAX_UPLOAD_MB} MB.")


def _workbook(data: bytes):
    _size(data)
    with ZipFile(io.BytesIO(data)) as archive:
        parts = archive.infolist()
        if (
            len(parts) > 300
            or sum(p.file_size for p in parts) > 40 * 1024**2
            or any(
                p.flag_bits & 1 or p.filename.lower().endswith(".bin") for p in parts
            )
        ):
            raise UploadError("Use a smaller workbook without encryption or macros.")
    # Third-party parser warnings can quote file contents. Report a generic
    # import issue rather than echoing an invalid cell into application logs.
    with warnings.catch_warnings():
        warnings.filterwarnings("error", category=UserWarning, module=r"openpyxl\..*")
        warnings.filterwarnings(
            "ignore", message="Workbook contains no default style.*"
        )
        return load_workbook(
            io.BytesIO(data), read_only=True, data_only=False, keep_links=False
        )


def worksheets(data: bytes) -> list[str]:
    try:
        book = _workbook(data)
        try:
            names = [ws.title for ws in book.worksheets if ws.sheet_state == "visible"]
            if not names:
                raise UploadError("The workbook needs a visible worksheet.")
            return names
        finally:
            book.close()
    except UploadError:
        raise
    except Exception:  # noqa: BLE001 - parser errors can contain private cell values
        raise UploadError(
            "Cannot open workbook. Save a values-only XLSX and try again."
        ) from None


def preferred_sheet(names: list[str]) -> str:
    for target in ("cleaned data", "catalogue", "products", "data"):
        for name in names:
            if name.strip().casefold() == target:
                return name
    return names[0]


def _excel_rows(sheet):
    # Ignore misleading worksheet dimension metadata. Bound real rows below.
    sheet.reset_dimensions()
    for cells in sheet.rows:
        row = []
        for cell in cells:
            if cell.data_type in ("f", "e"):
                raise UploadError(
                    "Paste formulas as values and resolve Excel errors before importing."
                )
            value = cell.value
            # A simple Excel code mask (00000) conveys significant leading zeros.
            if (
                cell.data_type == "n"
                and type(value) in (int, float)
                and value >= 0
                and int(value) == value
                and re.fullmatch(r"0{2,120}", cell.number_format or "")
            ):
                value = str(int(value)).zfill(len(cell.number_format))
            row.append(value)
        yield row


def _frame(records, excel=False) -> pd.DataFrame:
    header = next(records, [])
    if not header:
        raise UploadError(
            "This sheet or file is empty. Include headers and at least one product."
        )
    if len(header) > MAX_COLUMNS:
        raise UploadError(f"Provide a header row with 1 to {MAX_COLUMNS} columns.")
    if any(x is None or not str(x).strip() or len(str(x)) > 120 for x in header):
        raise UploadError("Use non-empty column names of up to 120 characters.")
    names = [str(check_cell(x)) for x in header]
    if len(set(names)) != len(names):
        raise UploadError(
            "Rename duplicate headers so each source column has a unique name."
        )
    rows = []
    length = 0
    for line, row in enumerate(records, 1):
        if line > MAX_ROWS or line * len(names) > MAX_CELLS:
            raise UploadError(
                f"Limit the sheet to {MAX_ROWS:,} records and {MAX_CELLS:,} data cells."
            )
        if excel and len(row) < len(names):
            row.extend([None] * (len(names) - len(row)))
        if len(row) != len(names):
            raise UploadError(
                f"Record {line:,} does not match the header width. Check delimiters and quotes."
            )
        length += sum(len(x) for x in row if isinstance(x, str))
        if length > 5_000_000:
            raise UploadError("Reduce the worksheet to five million text characters.")
        rows.append([check_cell(x) if x != "" else None for x in row])
    if not rows:
        raise UploadError("Add at least one data row below the headers.")
    return pd.DataFrame(rows, columns=names, dtype=object)


def read_uploaded_dataset(
    file_bytes: bytes, filename: str, sheet: str | None = None
) -> pd.DataFrame:
    _size(file_bytes)
    try:
        if filename.lower().endswith(".csv"):
            try:
                text = file_bytes.decode("utf-8-sig")
            except UnicodeDecodeError:
                text = file_bytes.decode("cp1252")
            if "\x00" in text or file_bytes.startswith(b"PK\x03\x04"):
                raise UploadError(
                    "Choose a comma-separated text file encoded as UTF-8."
                )
            return _frame(csv.reader(io.StringIO(text, newline=""), strict=True))
        if filename.lower().endswith(".xlsx"):
            book = _workbook(file_bytes)
            try:
                names = [
                    ws.title for ws in book.worksheets if ws.sheet_state == "visible"
                ]
                selected = sheet if sheet is not None else preferred_sheet(names)
                if selected not in names:
                    raise UploadError("Choose a visible worksheet.")
                with warnings.catch_warnings():
                    warnings.filterwarnings(
                        "error", category=UserWarning, module=r"openpyxl\..*"
                    )
                    return _frame(_excel_rows(book[selected]), excel=True)
            finally:
                book.close()
        raise UploadError("Select a CSV or XLSX file.")
    except UploadError:
        raise
    except Exception:  # noqa: BLE001 - parser errors can contain private cell values
        raise UploadError(
            "Unable to read file. Check CSV quoting or save a values-only XLSX."
        ) from None


def mapping_candidates(raw):
    choices = {key: [] for key in EXPECTED_COLUMNS}
    for header in raw:
        key = normalize_column_name(header)
        if key in choices:
            choices[key].append(header)
    return choices


def suggested_mapping(raw: pd.DataFrame) -> dict[str, str]:
    _, mapping, _ = normalize_headers(raw)
    return {
        target: source
        for source, target in mapping.itertuples(index=False, name=None)
        if target in EXPECTED_COLUMNS
    }


def map_columns(raw: pd.DataFrame, assignments: dict[str, str]) -> pd.DataFrame:
    """Each input is used at most once. Unassigned columns remain available."""
    rename = {v: k for k, v in assignments.items()}
    if (
        len(rename) != len(assignments)
        or not set(rename) <= set(raw)
        or not set(assignments) <= set(EXPECTED_COLUMNS)
    ):
        raise UploadError("Choose a different source column for each field.")
    used = set(assignments)
    columns = []
    for name in raw:
        target = rename.get(name)
        if target is None:
            target = name
            suffix = 2
            while (
                target in used
                or target in EXPECTED_COLUMNS
                or target in {"*", "_index"}
            ):
                target = f"{name}__{suffix}"
                suffix += 1
        used.add(target)
        columns.append(target)
    result = raw.reset_index(drop=True).astype(object)
    result.columns = columns
    return result
