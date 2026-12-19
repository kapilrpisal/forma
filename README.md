# Forma
Local product-data quality prototype. Explore a fixed-seed synthetic catalogue or upload CSV/XLSX, assess defects, review cautious transformations and export evidence. AI-assisted educational project, not a production governance system.

## Run locally on Windows
In a fresh checkout, run `py -m venv .venv` then `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`.
Start with `.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --browser.gatherUsageStats false`. Open the printed URL; stop with Ctrl+C.
This working `.venv` was created with `--system-site-packages` and is not isolated. For reproducibility use a fresh environment without that flag. The environment is excluded from Git.

## Workflow and scoring
Start with the synthetic catalogue or upload CSV/XLSX. Use Data Explorer and Quality Report, choose transformations in Cleaning Studio, then inspect the before/after scores, audit and Review Queue before exporting.
Each dimension score is 100 x (1 - failed checks / applicable checks). Completeness, validity, uniqueness and consistency are equally weighted; unavailable dimensions are excluded from the overall average. Denominators and rule-level findings are shown in the report.

## Scope and limitations
Rules are heuristics, not proof of correctness. Review flagged records and every proposed transformation against domain knowledge. Keep the original source and verify exports before downstream use.

XLSX import reads only the first worksheet. The exported workbook begins with a summary, so use a catalogue-first workbook or CSV for reimport. See PROJECT_STATUS.md for verification and limitations.

Run tests with .\.venv\Scripts\python.exe -m unittest test_app -v. Imports may log Streamlit bare-mode warnings.