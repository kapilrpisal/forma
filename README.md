# Forma

**Product catalogue quality and standardization** · Kapil Pisal

[Open Forma](https://forma-data.streamlit.app/) · [Run locally](#run-and-test) · [Verification record](PROJECT_STATUS.md)

Check a supplier spreadsheet, approve formatting changes and download a catalogue in the supplier’s original layout. Forma opens with an empty workspace. No account, API key or paid service is required.

![Empty workspace with supplier upload and sample CSV download](docs/screenshots/00-upload.png)

## Quick start for an analyst

1. **Upload** a CSV or values-only XLSX. To try Forma, select **Download sample CSV** and upload that file. Choose the worksheet, inspect the first five rows and check the record count.
2. **Match your columns** or open **Reuse mapping and rules** to add a saved JSON. Resolve competing matches and confirm skipped fields. Unmapped attributes remain in the file. Choose **Suggested rules** or **Start blank**, then **Load catalogue**. Loading a replacement starts a new history.
3. **Rules** lets you set your own checks. For example, choose **Compare numbers**, set Sale Price as the target, choose ≤ and select Regular Price. Name the rule and save it. Select an existing rule to edit, disable or remove it. **Download configuration** to reuse this setup on another delivery.
4. **Quality Report** shows which checks ran and why others skipped. **Data Explorer** lets you search, filter and compare the source and working copy.
5. **Cleaning Studio** lets you choose transformations, preview each operation and inspect projected violations. Check any conversions and aliases before **Apply changes**. A change to the rules, file, mapping or working data requires a fresh preview.
6. **Review Queue** lets you search or filter by severity, rule and column. Inspect the original, compare related records and enter only verified corrections. Changes trigger revalidation. **Undo last action** restores one prior snapshot. **Reset to original** restores source values and retains the audit.
7. **Export** the current catalogue as CSV or XLSX. **Prepare workbook** includes the cleaned catalogue first, plus originals, findings, rule coverage, scoring, mapping and audit. Unresolved values stay in the catalogue. Resolve business decisions with the supplier before a downstream import.

**Clear workspace** releases the session’s working data and history. Refreshing can also discard work. Neither action loads a sample.

![Eight sample products with six violations](docs/screenshots/01-overview.png)

[Explore](docs/screenshots/02-explorer.png) · [Rule editor](docs/screenshots/rules.png) · [Quality report](docs/screenshots/03-report.png) · [Preview](docs/screenshots/04-studio.png) · [Review](docs/screenshots/06-review.png) · [Export](docs/screenshots/08-export.png) · [Mobile](docs/screenshots/view-390.png)

## What the checks mean

The suggestions depend on the mapping. They check for missing SKUs, titles and prices, duplicate SKUs, invalid prices or inconsistent currency indicators, invalid quantities and surrounding title spaces. Add rules to any supplier column, including extra attributes.

| Check | Behaviour |
|---|---|
| Required / required when | Empty or whitespace-only cells fail. A conditional requirement runs only when another column equals the given text exactly. |
| Unique key | Select one to five columns, such as SKU and Size. All members of repeated complete keys fail. Outer spaces are ignored and case matters. |
| Allowed values / prefix / length | Match text exactly, check its start or count characters with inclusive bounds. |
| Number / text / range | Numeric text can pass a number check. Text checks storage type, so CSV values count as text. Numeric bounds are inclusive. |
| Compare numbers | Compare two populated numeric fields using ≤, <, =, ≥ or >. Incompatible inputs fail with a reason. |
| Price, quantity and whitespace | Check non-negative prices against currency indicators, require whole non-negative quantities or flag surrounding spaces. |

Each enabled rule can run once per row. Non-required checks skip blank targets and incomplete keys or comparison pairs. A price with an explicit currency indicator needs a compatible code. Disabled checks, non-matching conditions and skips are excluded. All severities contribute failures. Affected rows count each record once across all severities. Records needing review count rows with errors or warnings.

A dimension scores **100 × passed checks ÷ applicable checks**. Completeness covers requirements, uniqueness covers keys, consistency covers comparisons and whitespace, and validity covers the other checks. The overall score averages dimensions with applicable checks equally. No applicable checks means **N/A**. Both versions use the same current rules. The score measures rule compliance and cannot establish factual accuracy.

### Reuse a supplier configuration

Version 1 JSON contains the ordered headers, one-to-one mapping and validation rules. A rule stores its name, kind, columns, parameters, severity and enabled flag. Only supported conditions and operators are accepted. Reordered columns match by exact name. New columns are reported and retained. Missing or renamed headers block that configuration until you fix the file or remove the JSON and remap. Confirm before loading. The configuration excludes records, cleaning choices, aliases, decisions and history. Protect any sensitive rule parameters.

## File limits and data handling

- **Public site** — Use synthetic, public or non-confidential files. The Streamlit host processes uploads in server memory. Forma keeps working data in session state and does not deliberately write uploaded catalogues to disk, application logs or shared caches. This is a public demonstration with no enterprise access controls, residency commitments, durable storage or guaranteed erasure schedule. Download results before leaving.
- **Local use** — To keep files on a company machine, install the dependencies there and use the loopback address below. Follow company policy for uploads and downloaded copies.
- **Input** — Comma-separated UTF-8 CSV with Windows-1252 fallback, or visible values-only XLSX sheets. Use unique headers up to 120 characters. Limit each file to 5 MB, 10,000 rows, 50 columns, 120,000 data cells, 1,024 characters per cell and five million text characters overall. Workbooks are limited to 300 archive parts and 40 MiB expanded. Remove macros, formulas, errors and encryption.
- **Processing** — Up to 24 rules, 120,000 enabled rule–row pairs and 128 KiB of JSON. History holds up to 360,000 events. Combined reports above 850,000 data cells require separate downloads. Large exports can exceed reimport limits. Split large deliveries before loading.
- **Identifiers and types** — Store codes as text. Simple Excel integer masks such as `00000` recover displayed leading zeros. Lost digits, complex formats, styling and formula logic cannot be reconstructed. Date-like Excel values can export as text. Text-to-number conversions may look unchanged. Use a decimal point. Single-comma values without a decimal point stay unresolved.
- **Corrections** — Automatic cleaning only touches mapped fields. Explicit brand and category aliases match exactly after selected trimming. Mass normalization converts supported units to kilograms. No rows are removed, exchange rates applied or missing prices inferred. Row 1 is the first record after the header.
- **Spreadsheet safety** — XLSX writes strings literally and disables automatic hyperlinks and formulas. CSV quotes fields and prefixes formula-like text or headers with an apostrophe. This can change text and header matching. Spreadsheet programs can reinterpret CSV, including leading zeros. Prefer XLSX for downstream spreadsheets. Reimport starts a new audit.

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

Open [the local workspace](http://127.0.0.1:8502). Stop a foreground server with Ctrl+C. Use `python -m unittest tests.test_supplier.SupplierRelease.test_supplier_exports -v` in the active environment for the catalogue round-trip test.

## Verification and deployment

The release passed **56 automated tests**. In Chrome the eight-row synthetic sample produced six violations across six records. The default preview applied 15 operations and resolved the title whitespace issue. The five remaining findings cover a currency conflict, two rows sharing a SKU, a missing price and an ambiguous price. Both exports retained all eight records. See the [verification record](PROJECT_STATUS.md) and [deployment checklist](docs/DEPLOYMENT.md).

Streamlit Community Cloud runs `app.py` from `kapilrpisal/forma` on `main` using Python 3.12 and no secrets.

[Code walkthrough](LEARNING_GUIDE.md) · [Change history](CHANGELOG.md)

## Authorship

Forma is an independent project by Kapil Pisal, inspired by product data standardization work encountered during an internship at a recommendation technology company. All examples and measurements use synthetic data. No company data or commercial outcomes are claimed.

AI coding tools contributed substantially to the prototype and redesign, including implementation, tests, visual checks and documentation.
