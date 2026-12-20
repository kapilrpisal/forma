# Changelog

## Supplier workflow

- Replaced automatic demo loading with an empty uploader, downloadable eight-product sample, worksheet preview, explicit mapping confirmation and a separate workspace clear action.
- Added validation rules for arbitrary supplier columns, including composite keys, conditional requirements and price comparisons. Added version 1 JSON configuration reuse, coverage counts and skip explanations.
- Preserved supplier headers, padded IDs and unmapped attributes. Added explicit brand and category aliases, conservative comma handling, revision checks, supplier-labelled review and audit, and a rule coverage worksheet.
- Added 12 automated tests and optional signed-out Chrome verification. Previous fixed checks and the large seeded fixture remain available to the regression suite.

## Portfolio release

### Workflow
- Added visible worksheet selection, source previews, editable field mapping, literal search, explicit sorting and missing-value filters.
- Replaced immediate transformations with configurable previews against the current working copy. Added revision checks, one-step undo, reset, decision history and protected rejections.
- Added selectable review rows, duplicate comparisons, manual corrections, paired unit approvals and whole-catalogue revalidation.
- Added standalone XLSX and kept the complete evidence package, CSV files, executive summary and Markdown report.

### Accuracy and safety
- Made Cleaned Data the first worksheet and preferred it in older summary-first workbooks.
- Removed the score penalty for informational missing tokens. Made whitespace opportunities stable across numeric text conversion and withheld overall scores for wholly unknown schemas.
- Preserved ambiguous identifier tokens and checked precision on number parsing. Fixed spurious weight errors after CSV reimport.
- Bounded archives, file sizes, rows, columns, text and session history. Rejected worksheet formulas and replaced raw parser exceptions with user-facing messages.
- Added explicit string writes for spreadsheets, CSV quoting, header safeguards, per-session assessment state and revision-specific workbook downloads.

### Interface and structure
- Replaced the monolithic script with a Python pipeline and six Streamlit views. Preserved the original test imports and removed deprecated width arguments.
- Added a local Inter font, a teal wordmark with a Tabler stack symbol, icon navigation, responsive metric cards, severity and missing-value charts and readable evidence tables.
- Replaced the local-only privacy claim with server-side processing guidance. Pinned direct dependencies and expanded the suite from 18 to 44 tests.

## Original prototype

Seeded catalogue generator, CSV and first-sheet Excel import, four quality dimensions, conservative cleaning, read-only issue inspection and multi-sheet exports.
