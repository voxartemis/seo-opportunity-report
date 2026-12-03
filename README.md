# Tabular Report Automation

[![Validate](https://github.com/voxartemis/seo-opportunity-report/actions/workflows/ci.yml/badge.svg)](https://github.com/voxartemis/seo-opportunity-report/actions/workflows/ci.yml) · [Русская версия](README.ru.md)

**Turn two CSV/Excel exports into a validated, reconciled, readable Excel report.**

A Python automation portfolio project: read inconsistent exports, normalize keys and values, explain rejected rows, aggregate records, match two sources, and produce a formatted workbook. Column mappings and calculation rules live in JSON profiles rather than being hardcoded to one report.

Two included examples use the **same processing engine**:

| Example | Input | Result |
| --- | --- | --- |
| Reconciliation | Item quantities and amounts from two systems | Matching codes, differences, one-sided records, rejected rows |
| Analytics | Paid and organic traffic exports | Weighted engagement metrics, configurable segments, overlapping queries |

SEO is one example domain, not the scope of the tool. This is a local file-processing application, not an SEO strategy service, CRM integration, or universal arbitrary-schema importer.

## Try it

Python 3.11 or 3.12:

```bash
python -m pip install -r requirements.txt
python main.py --left examples/reconciliation/left.csv --right examples/reconciliation/right.csv --profile profiles/reconciliation.json --output reports/reconciliation.xlsx
```

Expected: **2 matched keys**, `DEMO-B` differs by 1 unit and 100 in amount, one record exists only on each side, and one input row is rejected with a reason.

Analytics example:

```bash
python main.py --left examples/analytics/left.csv --right examples/analytics/right.csv --profile profiles/analytics.json --output reports/analytics.xlsx
```

Expected: **2 matched keys**, 3 left and 3 right groups, 3 rejected rows across the two sources. All files under `examples/` contain synthetic data.

[Download example reconciliation workbook](examples/output/reconciliation.xlsx) · [Download example analytics workbook](examples/output/analytics.xlsx)

## What the workbook contains

- **Summary**: loaded, valid, rejected, blank rows, unique keys, and matches.
- **Rules**: profile, assumptions, metric definitions, and segment thresholds.
- **Left_clean / Right_clean**: normalized accepted rows with source row numbers.
- **Left_grouped / Right_grouped**: records aggregated by key.
- **Matched**: both sources side by side, with numeric deltas (`right - left`).
- **Only_left / Only_right**: keys present in one source only.
- **Issues**: source, row, field, original value, and reason for every validation problem.

Headers have filters, frozen panes, and readable widths. Imported text is written as literal text, including strings beginning with `=`. Output is written to a temporary file and replaced only after successful export. Input files cannot be overwritten by the output path.

## Profiles instead of a fixed report

Each JSON profile defines `left.columns`, `right.columns`, `metrics`, optional `excluded_keys`, and optional `segments`. See [the profile guide](docs/profiles.md).

Supported primitives:

- Types: non-negative numbers, integer counts, rates, durations.
- Aggregation: sum or weighted mean using a count metric.
- Matching: normalized string keys; one output row per key.
- Optional segmentation: ordered rules combining numeric conditions.

The included reconciliation profile has no analytics column names or segment rules. This demonstrates reuse of the pipeline without changing Python code. A new task outside these primitives still requires code changes.

## Parsing contract

CSV: UTF-8/UTF-8 BOM by default, comma/semicolon/tab detection, explicit encoding and delimiter available in profiles. XLSX: first worksheet. The header must appear within the first 25 records/rows; extra unrelated columns are ignored, ambiguous mappings fail with an explanation.

- `1 250,50` and `1250.50` are accepted.
- Rates accept `0.25`, `0,25`, or `25%`. Bare `25` is **rejected**, not guessed.
- Numeric durations are **seconds**; `HH:MM:SS`, Excel time objects, and timedeltas are also accepted. Raw Excel day-fraction numbers are not automatically interpreted as durations.
- Both sources use NFKC, case folding, and collapsed whitespace. Punctuation is preserved to avoid merging distinct item codes.
- Invalid rows are excluded from calculations and reported; empty rows are counted separately.
- A zero total weight produces an empty aggregate metric, not a fabricated zero.

## Analytics is a worked example

Weighted means use visits, after phrase normalization. Segmentation runs on grouped phrases and uses visits for minimum volume. `visitor_rows_sum` is explicitly a sum of row-level visitor counts, **not deduplicated unique visitors**. Aggregating rounded rates from exports is approximate. Engagement labels are configurable heuristics, not recommendations to buy ads or promises about conversion, CPA, or profit.

## Tests and CI

```bash
python -m unittest discover -s tests -v
```

CI checks Python 3.11 and 3.12 and runs both sample workflows. Tests cover localized data, numeric time regression, weighted aggregation, schema errors, source matching, corrupt rows, empty results, formula-like strings, failed export recovery, and legacy CLI aliases.

Dependencies are pinned in `requirements.txt`; this is not a full transitive lockfile.

## Migration and limits

The existing repository URL is retained. `--direct` / `--organic` remain aliases for `--left` / `--right`; the default profile is analytics. The output structure intentionally replaces the old five-sheet layout with an auditable ten-sheet report. [Migration notes](docs/migration.md).

No network service, web upload UI, scheduled runs, database writes, or external account access. Data stays in local input/output files. The tool loads inputs into memory; it is intended for bounded exports, not streaming large datasets. Leading zeros already lost by Excel cannot be recovered; store identifier columns as text. No claim of client delivery or SEO expertise is made by this demonstration.
