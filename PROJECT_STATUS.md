# Forma project status

[Public app](https://forma-data.streamlit.app/) · [Business quick start](README.md#quick-start-for-an-analyst) · [Repeat the browser tests](docs/DEPLOYMENT.md)

## Supplier workflow release

The app starts empty. Analysts supply their own catalogue or download and upload the fictional eight-product sample. Eight views support import, inspection, configurable rules, coverage and findings, approval, manual review and export. A new import requires explicit confirmation. Failed imports preserve the active workspace. Clearing it returns to an empty state.

## Verification record

The published baseline `c966520` passed 44 tests before changes. The updated Python 3.12 suite passed **56 tests with zero failures or errors**, including all original cases. The new tests use in-memory synthetic workbooks and CSV bytes. Ruff and ty checked the application modules and test code. The development agent API returned ready on a loopback instance and remains disabled in deployment.

| Local Chrome scenario | Verified outcome |
|---|---|
| Fresh session at 1366 × 768 | Empty upload page. Downloaded the sample and uploaded the resulting CSV. Seven suggested rules ran 55 checks. Six violations affected six records. |
| Cleaning and export | The default selection produced 15 operations on eight rows, one resolved finding and zero new ones. Reopened the CSV and 11-sheet XLSX. Checked nine headers, all eight records, `00017`, the trimmed title, original value, parsed price, currency, custom swatch and five remaining violations. |
| Independent XLSX | Chose Shipment in a two-sheet, three-record workbook. Mapped unfamiliar headers, including Ref No. Preserved a numeric ID displayed as `00017`, extra columns, whitespace and literal formula-like text in XLSX. Checked the intentional apostrophe in CSV. |
| Saved configuration | Added Offer ≤ List. The downloaded JSON restored the mapping and rules on the source workbook. The two findings CSV files matched byte for byte. After cleaning, the catalogue CSV matched another export after workbook and JSON reimport. |
| Review and recovery | Searched for the conflicting USD price, entered a verified correction, undid it, reset and undid reset. Duplicate headers and missing configuration columns produced messages. After both failures the working export was unchanged. |
| Session boundaries | A second clean context had no catalogue. The first export stayed unchanged. Clear workspace removed the active catalogue and restored the uploader. |
| Rule editor | Confirmed competing SKU suggestions, started blank, saw an unavailable score, created a numeric minimum, disabled and removed it. Unit tests cover the condition logic, malformed configurations, stale previews and rule limits. |
| Mobile at 390 × 844 | Uploaded the sample, opened rules, previewed, applied, inspected review and downloaded the cleaned CSV. The corrected title matched. Refresh showed the empty state. Wide tables scroll inside the grid. |

### Score cross-check

On the sample, completeness passes 23 of 24 checks, uniqueness 6 of 8, validity 13 of 15 and consistency 8 of 8 after trimming (7 of 8 before). Averaging dimensions yields 86.25 before and 89.375 after. The dashboard rounds for display. Most changes convert numeric text and do not fix a violation. Counts describe synthetic fixtures only.

## Limits and next checks

- Use public or non-confidential data on the shared server. Company files can be processed locally. There is no user authentication, durable audit database, retention guarantee or shared approval process. See [data handling and limits](README.md#file-limits-and-data-handling).
- The app preserves imported values as far as the documented formats allow. Check numeric conventions, currency codes, significant zeros and aliases with the supplier. Reports can exceed the upload limits. Keep separate catalogue downloads for reimport.
- Browser testing used headless Chrome and a simulated narrow viewport. Other browser engines, physical devices, screen readers, concurrent load, data residency and independent security assessments were outside this verification.
- Recheck signed-out access and exports after deployment or dependency changes. Profile dense failures and simultaneous sessions before increasing limits. The original large synthetic benchmark remains a regression fixture only.

## Design research

Public product documentation informed the interaction choices. These references describe product workflows. No third-party dashboard screenshots or brand assets are bundled.

- [Linear issue filters](https://linear.app/docs/filters) and [Stripe Dashboard search](https://docs.stripe.com/dashboard/search) informed the search and filter layout.
- [Vercel Observability](https://vercel.com/docs/observability) and [Monte Carlo data operations](https://docs.getmontecarlo.com/docs/data-operations-dashboard) informed the path from summary metrics to severity and individual records.
- [Ataccama quality dimensions](https://docs.ataccama.com/ataccama-one-agentic/latest/data-quality/data-quality-dimensions.html), [Soda checks](https://docs.soda.io/) and [Great Expectations validation results](https://docs.greatexpectations.io/docs/core/introduction/gx_overview/) informed the separation of rule outcomes from the headline score.
- [Microsoft Fabric monitoring](https://learn.microsoft.com/en-us/power-apps/maker/data-platform/fabric-link-monitoring-dashboard) informed the use of a status summary alongside inspectable errors.
