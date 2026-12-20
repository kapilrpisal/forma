# Learning Forma

A supplier sent a new spreadsheet. Can we format it consistently without dropping products, guessing prices or hiding problems? The code separates **detecting a problem**, **proposing a change** and **recording a decision**. Follow one record through those steps before reading the whole application.

## 1. Start small

Follow the [installation steps](README.md#run-and-test). Activate your environment or open its Python interpreter. Run the following from the project root.

```python
import pandas as pd
from src.workspace import Workspace
from src.configuration import defaults
from src.ingestion import suggested_mapping

raw = pd.DataFrame({
    "SKU": ["001", "002"],
    "Name": [" USB-C Hub ", "Mouse"],
    "category": ["tech", "Electronics"],
    "price": ["CAD 19.99", "EUR 20"],
    "currency": ["cad", "CAD"],
    "qty": ["5", "-2"],
})
mapping = suggested_mapping(raw)
w = Workspace(raw, "Study sample", mapping, rules=defaults(mapping))
print(w.mapping)
print(w.report["findings"][["row", "column", "rule"]])
rules = {"whitespace": True, "category_alias": ("tech", "Electronics"), "currencies": True,
         "prices": True, "quantities": True}
preview = w.propose(rules)
print(preview.audit)
w.apply(rules)
print(w.current)
print(w.report["findings"][["row", "column", "rule"]])
w.undo()
pd.testing.assert_frame_equal(w.current, w.original)
```

The first row becomes easier to use. Its identifier still reads `001`. In the second row the price says euros and the currency field says Canadian dollars. Both values remain intact. The negative quantity also needs review. Inspect `w.audit` after the undo. The values return to their starting point and the history still shows the work.

## 2. Read the Python building blocks

- A **function** takes arguments, performs a job and optionally returns a value. `parse_price` returns two items. Write `amount, problem = parse_price("CAD 3", "CAD")` to unpack them.
- A **dictionary** associates keys with values. `rules.get("prices")` returns a truthy value only when that option is enabled. `CATEGORY_MAP` turns recognized aliases into labels.
- A **list** keeps order and duplicates. A **set** keeps unique members. A **tuple** is an ordered group that can be a dictionary key. Forma uses tuples to identify cells and findings.
- A **class** bundles data with functions called methods. `self` refers to one particular instance. Each `Workspace` stores one catalogue. The `Preview` dataclass groups the proposed frame, changes, assessment, revision and options.
- `str | None` means text or an absent value. Type hints help readers and static checkers. A runtime check still has to reject an invalid upload.
- A **context manager** such as `with ZipFile(...)` closes resources even if an exception interrupts the work. `UploadError` gives a user-facing description without copying private input into error messages.
- A **decorator** modifies how a function is called. `@st.dialog` opens a focused interaction. The upload page creates the fictional CSV only when a visitor requests it.
- An **iterator** supplies one item at a time. Iterating spreadsheet rows lets the importer stop at a limit before building a giant DataFrame.

## 3. Trace the data

### Entry point and session

[app.py](app.py) imports the public functions used by the original tests. When Streamlit executes the entry point, the `__main__` guard calls `src.ui.run`. Importing the functions for a test skips the interactive application.

[The shell](src/ui/__init__.py) builds eight `st.Page` entries. A selected page runs through `st.navigation`. A sidebar button requests a destination and `st.switch_page` changes routes. Only the current page renders. The workspace lives in `st.session_state`, which persists through widget reruns in one browser session. A second session gets its own workspace. A browser refresh can create a new one.

[Common UI helpers](src/ui/common.py) format headings and metrics, load local icons and convert mixed values for display. Dynamic names in HTML are escaped so characters such as `<` do not become markup. Use a native widget for controls. [Theme settings](.streamlit/config.toml) specify colours, a local font, radii and upload configuration. [Scoped styles](assets/style.css) handle layout and mobile reflow.

### Build a dataset

[demo.py](src/demo.py) provides the eight-record download through `supplier_sample()`. The separate regression fixture uses `np.random.default_rng(seed)`. Starting with the same seed and pinned libraries repeats the choices. It builds rows, injects different defects into sampled positions, then appends exact copies. The samples can overlap. Adding all defect percentages will not give the number of affected products.

[schema.py](src/schema.py) centralizes the expected columns, required subset, aliases, missing tokens, category names, supported currencies, stock labels, mass factors and capacity limits. These are assumptions for this retail example. Read them before applying rules to another industry.

[ingestion.py](src/ingestion.py) reads uploaded bytes with `io.BytesIO` or `io.StringIO`. CSV uses a strict comma parser. XLSX is a ZIP archive of XML parts. The code checks archive size and content, lists visible sheets and opens the requested one read-only. Formulas and Excel error cells require a values-only copy. Every row must fit the header and capacity limits.

The upload screen uses `mapping_candidates` and asks for confirmation on conflicts. The helper `suggested_mapping` recognizes aliases such as SKU and qty. `map_columns` validates one-to-one choices and renames fields without dropping an unassigned column. Conflicting names get suffixes. `w.raw` has the imported names, `w.original` has the mapped names, and `w.current` is the editable version.

### Essential Pandas operations

| Expression | What to look for |
|---|---|
| `df.shape` | Row and column counts |
| `df["price"]` | A Series representing one column |
| `df.at[0, "price"]` | One value, selected by index label and column |
| `df.iloc[[0]]` | A one-row DataFrame selected by position |
| `df.reset_index(drop=True)` | Consecutive labels from zero so display row 1 maps to index 0 |
| `df.copy(deep=True)` | A separate working frame for the scalar data used here |
| `series.map(is_missing)` | One Boolean per value, also called a mask |
| `df.loc[mask]` | Only the rows selected by the mask |
| `df.duplicated(keep=False)` | Every row belonging to an exact duplicate group |
| `series.nunique()` | Number of distinct non-null entries |
| `df.groupby("rule").size()` | Number of findings under each rule |
| `pd.concat([...], ignore_index=True)` | Append records or audit entries and refresh the index |
| `df.itertuples(index=False)` | Iterate through values for export |

Use `dtype=object` when a price column can legitimately contain both numbers and text awaiting review. Creating a table that infers all IDs as integers would turn `001` into `1` before cleaning begins.

### Parsing and validation

[values.py](src/values.py) distinguishes a real null from a string such as `N/A`. `values_equal` also distinguishes the text `"10"` from the number `10`. That matters because parsing changes the type even if the displayed values appear identical.

`parse_number` accepts ordinary decimal notation and correctly grouped thousands. It rejects booleans, non-finite values, malformed grouping and unsafe precision. `parse_price` separately compares currency codes and symbols with the currency field. A conflict returns a reason for review. A dollar sign alone needs a compatible currency field. The code never looks up an exchange rate.

The UI always supplies a rule list. [configuration.py](src/configuration.py) validates the versioned settings and [rules.py](src/rules.py) evaluates them against the original supplier headers. The worksheet and any saved mapping are confirmed before creating a workspace. The `supplier` method restores source names by position. Required checks count blanks. Most other checks skip them. Disabled checks do not affect scores. All enabled violations count, including Info. Supplier mode also holds single-comma numbers without a decimal point for review.

### Legacy benchmark used by regression tests

The following benchmark and outlier checks describe the older fixed checks retained for calls without a rule list. [validation.py](src/validation.py) creates masks and counters. A check increments the applicable count. A failed check increments the failure count and adds a finding. Some operations, such as counting all missing cells, work on a whole mask. Informational observations can be added without incrementing failures.

Exact duplicate rows and duplicate identifiers answer different questions. Two items may share an ID but disagree on price. Comparing the full row misses that risk. Repeated identifiers use trimmed, case-sensitive non-missing text. Both members are flagged because row order gives no evidence of which is authoritative.

For outliers, group valid non-negative prices by standard category and currency. Require at least 20 values. The first and third quartiles are the 25th and 75th percentiles. Their difference is the interquartile range, or IQR. If IQR is positive, flag values below `max(0, Q1 − 3 × IQR)` or above `Q3 + 3 × IQR`. An expensive product might be legitimate, so this adds information only.

### Calculate a score by hand

[scoring.py](src/scoring.py) checks that failures fit between zero and opportunities. For 5 failures among 100 checks, the score is `100 × (1 − 5 / 100) = 95`. A dimension with no opportunities gets `None`. For available scores 95, 90 and 100, the overall result is 95. Giving the unavailable dimension 100 would inflate the result.

On the legacy regression fixture, uniqueness has 2,562 row checks plus 2,543 populated-ID checks. Its 124 duplicate-row failures and 231 duplicate-ID failures give `100 × (1 − 355 / 5,105) = 93.05` rounded to two decimals. Some rows fail both checks. They contribute once to the distinct record count.

`compare_assessments` builds sets of `(row, column, rule)`. Old minus new gives resolved findings. New minus old gives new findings. Their intersection gives persistent findings. A changed value can still fail the same rule. Source positions remain stable because cleaning preserves row count and order.

### Preview, commit and review

[cleaning.py](src/cleaning.py) starts from a copy and calls a small `change` helper for each actual modification. A cell can change twice, for example once when trimming whitespace and once when mapping an alias. The log captures the intermediate value. Converting 500 g to 0.5 kg updates the measurement and unit together. Converted mass uses 15 significant digits for spreadsheet portability. Unknown units remain unchanged.

[workspace.py](src/workspace.py) tracks a revision number. A proposal belongs to the revision and options used to create it. Saving another edit invalidates the proposal. A rejected proposal protects its field from the next bulk run, including the matching measurement field when needed. A manual decision can supersede it. A reviewed flag does not remove a failed check.

The workspace keeps one previous snapshot and a longer append-only session log. Undo swaps the data and decisions back and records that action. Reset restores mapped values. Loading a different file starts a different workspace. Download evidence before switching datasets.

### Follow the views

| File | Try this |
|---|---|
| [overview.py](src/ui/overview.py) | Compare the dashboard totals with the filtered Quality Report. The same module renders both views. |
| [importer.py](src/ui/importer.py) | Change a worksheet, inspect the preview and map a custom identifier. |
| [builder.py](src/ui/builder.py) | Add a composite key, save its JSON and reimport it with the same headers. |
| [explorer.py](src/ui/explorer.py) | Search is literal so typing a regular expression cannot execute it. |
| [studio.py](src/ui/studio.py) | Preview, disable a rule and see why the preview must be recalculated. |
| [review.py](src/ui/review.py) | Select an ID collision, compare the rows and check the history after a decision. A form sends the replacement on submit. |
| [export.py](src/ui/export.py) | Prepare a workbook, make an edit, then return. The old revision cannot supply a stale workbook. |

[reporting.py](src/reporting.py) serializes a frame into bytes for download. The CSV writer quotes every cell and protects formula-like text. XlsxWriter writes literal strings and disables automatic links and formulas. The first worksheet is Cleaned Data. Both source versions, findings, summaries, profiles and audit are included in the full package. Uploaded files never become Git assets.

## 4. Make a change safely

1. Run `git status --short --branch` and read any existing changes. Keep other people's edits intact.
2. Use `git switch -c codex/stock-rule` from the branch you intend to extend.
3. Add a small failing test in `tests/`. Run `python -m unittest discover -v` from the active environment.
4. Implement the rule. Include examples where the rule should skip a row. Check the preview and export.
5. Use `git diff` and `git diff --check`. Stage the intended files by name. Inspect `git diff --cached` before committing.
6. Commit a short explanation, for example `git commit -m "Flag conflicting stock labels only when quantity is valid"`. Use `git log --oneline -5` to find the checkpoint. To inspect an old version without replacing current edits, use `git show <commit>:src/validation.py`.

## 5. Twenty interview questions

Practise answering with a specific rule, a counterexample and a test.

1. What decision should a retail analyst make after seeing a high score and a large queue?
2. Why preserve both source headers and normalized headers?
3. How do you avoid losing the leading zeros in a supplier ID?
4. How does a Boolean mask differ from filtering one record at a time?
5. What is the difference between an actual null and a placeholder?
6. Why check exact duplicates separately from ID collisions?
7. How can five findings affect only two records?
8. What happens to the denominator when a required column is absent?
9. How should a dimension with no applicable checks affect the average?
10. What would change if a business weighted validity twice as heavily as consistency?
11. Why is a price outlier grouped by currency and category?
12. What goes wrong with a zero-IQR group?
13. What evidence would you require before converting a currency?
14. How does the app prevent kilograms from being applied twice?
15. Why compare finding identities instead of subtracting the totals?
16. How does a session revision protect against a stale preview?
17. Why is it safe to cache the demo but risky to cache uploaded catalogues globally?
18. How do you demonstrate that rejected suggestions survive bulk cleaning?
19. Which spreadsheet behaviours can invalidate a CSV round trip?
20. What changes would you make to handle a million records and several simultaneous reviewers?

## 6. Ten independent exercises

1. Generate 100 base rows with two seeds. Explain which counts change.
2. Add an identifier alias and test a collision with a canonical column.
3. Add a category spelling and show that an unknown category survives.
4. Add a mass alias and test positive, zero, negative and missing weights.
5. Write a unit test for each boundary of the product ID pattern.
6. Calculate a three-dimension weighted score by hand and recreate it in a separate function.
7. Add a filter for records with multiple issues and verify the unique row count.
8. Add a supplier-level quality summary with denominators and a small-group warning.
9. Design a multi-step undo stack with a memory budget. Test undo after reset and after a rejection.
10. Prototype chunked CSV ingestion. Explain how you will detect cross-chunk duplicates and compute global quartiles before claiming parity with the current validator.
