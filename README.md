# Forma

**Product catalogue quality and standardization** · Kapil Pisal

**[Open the live demo](https://forma-data.streamlit.app/)** · [Run locally](#run-and-test) · [Verification results](PROJECT_STATUS.md)

A supplier can list the same product twice, quote a euro price on a Canadian-dollar row, or supply grams in a kilogram field. Forma helps an analyst see which issues can be standardized, which need a supplier check, and what changed before the next import.

![Forma overview showing 2,562 synthetic records, quality dimensions and issue counts](docs/screenshots/01-overview.png)

## Take a tour

The demo opens with a fictional retail catalogue. No account, upload or API key is required. Try the sample first and keep confidential data off the public server.

1. **Overview** shows why a score of 97.1 can coexist with 56.2% of rows needing attention. Hover over the severity chart and compare the most affected fields.
2. **Data Explorer** lets you search for `mouse`, filter categories, sort, profile columns and compare the source with the working copy. Download a sample or choose **Import catalogue** to map another file.
3. **Quality Report** shows which checks ran. Filter by severity, dimension or rule. Inspect the failing rows and the missing-value chart.
4. **Cleaning Studio** lets you preview eight rules, compare proposed values, inspect remaining issues and apply the selected changes. Disable stock standardization if you want to try accepting a proposal by hand.
5. **Review Queue** lets you select a finding, compare duplicate IDs, accept or reject a correction, or enter a verified value. Revalidation runs on the whole catalogue. Undo reverses the last action. Reset restores the imported values and retains the audit.
6. **Export** supplies the working catalogue, original values, column mapping, executive summary, scores, quality report, issues and history. Reimport the workbook to start another session from **Cleaned Data**.

![Cleaning Studio showing a preview with stock standardization disabled](docs/screenshots/04-studio.png)

[Explorer](docs/screenshots/02-explorer.png) · [Quality report](docs/screenshots/03-report.png) · [Review queue](docs/screenshots/06-review.png) · [Export](docs/screenshots/08-export.png) · [Mobile overview](docs/screenshots/view-390.png)

## Reproduce the demo

NumPy seed 42 generates 2,500 synthetic products and appends 62 duplicate rows. The generator deliberately injects aliases, placeholders, invalid numbers, incompatible currency labels, repeated IDs and unusually high prices. No private catalogue is shipped.

| Measured on the synthetic catalogue | At import | All eight rules applied |
|---|---:|---:|
| Records | 2,562 | 2,562 |
| Overall score out of 100 | 97.10 | 97.82 |
| Total findings | 2,256 | 897 |
| Errors | 568 | 568 |
| Warnings | 1,534 | 304 |
| Informational findings | 154 | 25 |
| Distinct records with an error or warning | 1,439 | 650 |

The all-rules run recorded **1,588 operations on 1,139 records**. It resolved 1,359 findings and introduced zero. The 568 errors remain visible. Product information, currency conversions and duplicate removal require independent evidence. The screenshots use a different rule selection to illustrate manual review.

## Run and test

Use Python 3.12 from the project root. The pinned runtime dependencies also run the tests.

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -v
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8502
```

**macOS or Linux**

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -v
.venv/bin/python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8502
```

Open [the local workspace](http://127.0.0.1:8502). Stop a foreground server with Ctrl+C. Use `python -m unittest tests.test_pipeline.Workflow.test_default_demo_round_trips -v` in the active environment for the catalogue round-trip test.

## What the score means

Each dimension uses **100 × (1 − failed checks / applicable checks)**. The overall score averages available dimensions equally. A dimension with no checks is unavailable. Forma withholds the overall score if no catalogue field is recognized.

| Dimension | What contributes |
|---|---|
| Completeness | One check per supplied cell plus a failed check per record for every absent required column. A missing column produces a single schema finding. |
| Validity | Rules for populated fields, including the identifier convention, taxonomy, numeric formats, supported currencies and mass units. Parsed prices get a separate sign check. |
| Uniqueness | Each row and populated identifier. All members of duplicate groups fail. ID comparison trims edges and preserves case. |
| Consistency | Whitespace checks on populated cells, canonical forms where recognized, and stock agreement where quantity is valid. |

A finding identifies a row, field and rule. Several can affect the same row. Only errors and warnings count toward records needing review. Informational signals include textual placeholders, capitalization variants and prices outside the three-IQR fences for a recognized category and currency with at least 20 usable prices and positive IQR. They carry no extra score penalty. The total measures rule compliance. A correct-looking price can still be factually wrong. Compare similar schemas and check denominators after edits.

## Data contract and safeguards

- CSV uses comma delimiters and UTF-8 with a Windows-1252 fallback. XLSX supports visible sheets with values only. Use unique headers and convert formulas to values first. Store codes with leading zeros as text.
- Required fields are `product_id`, `product_name`, `category`, `price`, `currency` and `quantity`. Optional fields include `brand`, `weight`, `unit`, `supplier` and `stock_status`. Extra columns remain available. Check alias mappings and placeholder conventions before cleaning.
- Limits are 5 MB per upload, 10,000 rows, 50 columns, 120,000 data cells and 1,024 characters per value. Expanded workbooks, text volume and history have additional bounds. Combined reports over 850,000 data cells require separate exports.
- Processing runs in memory on the Streamlit server. Only the synthetic sample is shared through Streamlit's data cache. Closing, refreshing or replacing a session can lose changes. Download the audit first. Use non-sensitive files on shared hosting.
- XLSX writes formula-like values and URLs as literal text. CSV quotes fields and prefixes risky text with an apostrophe. CSV cannot preserve all types or distinguish blanks from empty strings. A spreadsheet editor can reinterpret CSV when reopening or resaving it. Prefer XLSX for identifiers and untrusted text. See [OWASP's CSV injection guidance](https://community.owasp.org/attacks/CSV_Injection).
- The app preserves imported values separately. It does not reproduce workbook styles, macros, formulas or a byte-for-byte source file. Reimport starts a new history. The in-memory audit is intended for analysis and has no tamper-resistance guarantees.

## Architecture

| Path | Responsibility |
|---|---|
| `app.py`, `src/ui/` | Streamlit entry point, routing, dialogs, ECharts charts and session controls |
| `src/demo.py`, `src/schema.py` | NumPy generator, configurable field conventions, taxonomy and conversion factors |
| `src/ingestion.py`, `src/values.py` | Bounded CSV and openpyxl reads, column assignments and conservative parsers |
| `src/validation.py`, `src/scoring.py` | Pandas profiles, findings, applicability counts and before/after comparisons |
| `src/cleaning.py`, `src/workspace.py` | Proposed changes, approvals, corrections, undo and reset |
| `src/reporting.py` | CSV, Markdown and XlsxWriter workbooks |
| `test_app.py`, `tests/` | Original regressions and extended integration tests |

The app uses the bundled Streamlit chart engine, self-hosted [Inter](assets/Inter-LICENSE.txt), [Tabler icons](assets/Tabler-LICENSE.txt) and Streamlit Material symbols. No remote analytics or model API is required by the application.

## Deployment

[Forma on Streamlit Community Cloud](https://forma-data.streamlit.app/) runs `app.py` from the `main` branch of `kapilrpisal/forma` with Python 3.12. No secrets are required. See the [deployment and verification checklist](docs/DEPLOYMENT.md) to reproduce the setup.

[Verification and limitations](PROJECT_STATUS.md) · [Code walkthrough](LEARNING_GUIDE.md) · [Change history](CHANGELOG.md)

## Authorship

Kapil Pisal's educational portfolio project. AI coding tools contributed substantially to the prototype and redesign, including implementation, tests, visual checks and documentation. All reported results come from synthetic records. No commercial outcomes are claimed.
