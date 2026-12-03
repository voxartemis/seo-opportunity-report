# Migration from the original report script

The repository URL and Python entrypoint remain unchanged. `--direct` and `--organic` continue to work; new integrations should use domain-neutral `--left` and `--right` with an explicit `--profile`.

## Intentional result changes

- Output changed from five analytics sheets to ten general-purpose sheets. Downstream scripts expecting old sheet names need updates.
- Both sources use identical Unicode/case/whitespace normalization. Punctuation is preserved. The original organic-only punctuation removal has been removed.
- Numeric duration input means seconds, not pandas' default nanoseconds.
- Explicit percent strings and localized decimal numbers are supported. Bare numeric rates above 1 are rejected because their units are ambiguous.
- Every required numeric value is validated. Invalid bounce rates no longer silently participate in incomplete comparisons. Rejected rows are visible in Issues.
- Metric averages are weighted by visits. Segmentation runs after grouping phrases, so duplicated phrases can move between groups.
- Minimum analytics volume now uses visits rather than summed row-level visitor counters. `visitor_rows_sum` is not a unique-visitor estimate.
- Campaign, ad and search-engine metadata are no longer required for the analytics profile. The generic processing schema uses only keys and metrics. These metadata columns are ignored, not carried into the workbook.
- Header position is detected rather than hardcoded to row five of every XLSX.
- Old sample inputs are retained as regression fixtures. The stale generated five-sheet workbook is removed; current example outputs are under examples/output.

## Verification on the original fixtures

With pandas 2.2.3 / openpyxl 3.1.5, the new pipeline read 750 left and 7,735 right rows. It accepted 389 and 7,475 rows respectively, rejecting 361 and 260 with reasons. The original fixtures still produce zero matched keys. The new synthetic examples deliberately contain two matches each, making the comparison feature inspectable.

These counts differ from the original pipeline by design: it handled missing values, undefined phrases, punctuation and metrics differently. The Issues and clean sheets provide row-level evidence of the current decisions.

## Scope

This update is a local CLI/core refactor with documentation and reproducible examples. It does not publish private input data, change repository visibility, add a web application, or rename the GitHub repository.
