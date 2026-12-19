# Forma project status

## Release assessment

[Forma is live on Streamlit Community Cloud](https://forma-data.streamlit.app/) from the public [GitHub repository](https://github.com/kapilrpisal/forma). Use the synthetic sample or non-sensitive data. The checks below cover the release and do not guarantee ongoing availability.

The six views cover catalogue inspection, rule evidence, previewed standardization, human decisions, revalidation and export. The synthetic sample is generated on demand. The [README](README.md) includes measured results, installation and data limits.

## Verification record

- The original 18 unittest cases passed before changes and remain in the suite. The final isolated run passed **44 tests with zero failures or errors**. See `test_app.py` and `tests/`.
- Verified Python 3.12.6 on Windows with system packages disabled and the six pinned dependencies in `requirements.txt`. `pip check` found no conflicts. A Python 3.12 Linux x86-64 wheel resolution dry run succeeded. Community Cloud started the app with Python 3.12 selected.
- A signed-out Chrome session loaded all six hosted views and the Inter font. Applying all eight rules and reimporting the ten-sheet workbook from **Cleaned Data** preserved 2,562 records, with 897 findings and 650 records needing review. A second, independent session opened the original demo with 2,256 findings.
- Ruff and ty passed for the application modules and extended tests. Playwright, Ruff and ty were installed separately from runtime dependencies. Streamlit's development-only agent API returned ready on all six pages. The deployment config leaves this API disabled.
- Headless Chrome loaded every page at 1366×768, 1440×900, 1920×1080 and 390×844. All 24 combinations passed the page-width check and checks for overflow in headings, buttons, metric cards, legends and dimension labels. No page errors were reported. Wide grids scroll internally.
- Local browser automation used synthetic content only. Mobile checks used a resized viewport. No physical device, screen reader, other browser engine, concurrent load test or independent security assessment was used.

## Browser walkthrough

| Step | Observation | Result |
|---|---|---|
| 1. [Overview](docs/screenshots/01-overview.png) | The demo opens directly with 2,562 records and 2,256 findings. | Passed |
| 2. [Explore](docs/screenshots/02-explorer.png) | Searching for mouse returned 75 rows. The column profile appeared. | Passed |
| 3. [Assess](docs/screenshots/03-report.png) | Reviewed scoring evidence and opened the missing-value breakdown. | Passed |
| 4. [Preview](docs/screenshots/04-studio.png) | Disabled stock standardization and previewed 1,461 operations affecting 1,049 records. | Passed |
| 5. Apply | Verified the history and the projected 1,024 remaining findings. | Passed |
| 6. [Review](docs/screenshots/06-review.png) | Selected a duplicate, exposed its ID comparison, filtered stock issues, rejected then accepted one suggestion, and entered a manual correction on another record. | Passed |
| 7. [Export](docs/screenshots/08-export.png) | Downloaded all 11 outputs, including the single-sheet catalogue and ten-sheet evidence package. | Passed |
| 8. Reimport | Reopened the package with Cleaned Data selected, then the CSV. Independent reads of both and the standalone XLSX found the same 1,022 finding identities, 745 review rows and 97.746 score. | Passed |
| 9. Switch | Imported a separate one-record CSV. Confirmed no previous workbook download remained. | Passed |
| 10. Reset | Reloaded the full synthetic demo. Session-level reset and undo are also covered by automated tests. | Passed |

The all-rules benchmark in the README is separate from this walkthrough. It retains all rows and reduces the number of records with an error or warning from 1,439 to 650. Completeness, validity and uniqueness remain unchanged. The consistency score rises from 97.14 to 100 under the configured rules.

## Final review

**Data engineering.** Reimporting converted weights originally caused 81 false errors from excess numeric precision. The conversion now rounds computed mass to 15 significant digits and writes small CSV numbers in fixed notation. Tests compare every demo cell, within numeric tolerance, along with scores and issue counts. Company-specific definitions still require review, especially tokens such as NA, category aliases, mixed currency labels and ID conventions.

**Software engineering.** A separate session object owns the source, working frame, preview, decisions, audit and one undo snapshot. Workbook downloads are tied to the revision. Input boundaries constrain malformed or excessive data. XLSX archives are limited to 300 parts and 40 MiB expanded. Session history stops at 360,000 events. Memory still depends on concurrent sessions and issue volume. The app has no authentication, long-term storage, shared review, rate limiting or compliance audit trail.

**Design.** The prototype used a clipped heading, radio navigation and a quality label that could obscure the review burden. The first visual pass adjusted spacing, icons and mobile action grouping. The second improved page transitions, table density, duplicate inspection and download layout. Numeric labels accompany colours. [Small-screen layout](docs/screenshots/view-390.png) prioritizes the headline values. A keyboard and screen reader review remains advisable before claiming accessibility conformance.

**Recruiting.** A short demonstration can show why a high quality score still leaves significant review work. Inspect an ID collision and a currency conflict, then show the audit and the unchanged row count. Avoid extrapolating time savings or revenue effects from synthetic data.

## Design research

Public product documentation informed the interaction choices. These references describe product workflows. No third-party dashboard screenshots or brand assets are bundled.

- [Linear issue filters](https://linear.app/docs/filters) and [Stripe Dashboard search](https://docs.stripe.com/dashboard/search) informed the search and filter layout.
- [Vercel Observability](https://vercel.com/docs/observability) and [Monte Carlo data operations](https://docs.getmontecarlo.com/docs/data-operations-dashboard) informed the path from summary metrics to severity and individual records.
- [Ataccama quality dimensions](https://docs.ataccama.com/ataccama-one-agentic/latest/data-quality/data-quality-dimensions.html), [Soda checks](https://docs.soda.io/) and [Great Expectations validation results](https://docs.greatexpectations.io/docs/core/introduction/gx_overview/) informed the separation of rule outcomes from the headline score.
- [Microsoft Fabric monitoring](https://learn.microsoft.com/en-us/power-apps/maker/data-platform/fabric-link-monitoring-dashboard) informed the use of a status summary alongside inspectable errors.

## Next verification

1. Repeat the [signed-out checks](docs/DEPLOYMENT.md) after changes to dependencies, session handling or workbook generation.
2. Add supplier-specific contracts and support locale-specific numeric syntax only after defining acceptable formats with a data owner.
3. Profile dense failure cases and simultaneous users before increasing limits. Add retention controls, access management and durable review history before accepting confidential data.
