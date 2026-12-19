# Forma learning guide

## The business problem
Product catalogues from different suppliers can contain gaps, mixed formats and duplicate IDs. Defects propagate into pricing, inventory and reporting. A quality check makes those risks visible before use.
## Four dimensions
Completeness measures presence; validity checks rules; uniqueness finds repeated rows or IDs; consistency checks common representations. Each needs a denominator. A high score means only that configured checks passed.
## Safe transformation
Keep the original and change a copy. Do not invent missing values or delete ambiguous rows. Unit conversion requires compatible units; currency conversion requires a rate and date. Inspect each change and unresolved issue before export.
## Practice
Start with the demo and inspect findings and rules. Compare before and after only when checked fields and denominators are comparable. Try empty data, missing columns, invalid numbers and duplicate IDs. Add a test for each new rule and its ambiguous cases.
This is a portfolio prototype, not a production governance system. Real deployments need schema contracts, access controls, performance limits and monitoring.
