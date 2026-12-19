"""Streamlit entry point and compatibility exports for the original test suite."""

from src.cleaning import clean_dataset
from src.demo import generate_demo_catalogue
from src.ingestion import read_uploaded_dataset
from src.reporting import (
    create_excel_workbook,
    csv_bytes,
    spreadsheet_safe_frame,
    spreadsheet_safe_value,
)
from src.schema import CLEANING_OPTIONS, DIMENSIONS, REQUIRED_FIELDS
from src.scoring import compare_assessments
from src.validation import assess_quality

__all__ = [
    "CLEANING_OPTIONS",
    "DIMENSIONS",
    "REQUIRED_FIELDS",
    "assess_quality",
    "clean_dataset",
    "compare_assessments",
    "create_excel_workbook",
    "csv_bytes",
    "generate_demo_catalogue",
    "read_uploaded_dataset",
    "spreadsheet_safe_frame",
    "spreadsheet_safe_value",
]

if __name__ == "__main__":
    from src.ui import run

    run()
