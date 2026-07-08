# Search Query Opportunity Report Automation

[🇷🇺 Русская версия](README.ru.md)

## About the Project

This project processes search query analytics exports in `xlsx` and `csv` formats.

The demo uses sample files modeled after Yandex Metrica exports:

* “Direct, Summary”
* “Search Queries”

The workflow can be adapted for other analytics exports with similar search-query and behavior-metric data.

The script:

1. accepts two input files: a paid search report and an organic search query report;
2. validates that required columns are present;
3. analyzes search phrases and behavior metrics;
4. segments queries into high quality and low quality groups;
5. detects overlaps between Direct and Organic search queries;
6. generates a final `xlsx` opportunity report with 5 sheets.

As a result, raw analytics exports are transformed into a structured opportunity report that highlights strong, weak, and overlapping search queries.

## Problem the Script Solves

The script is not just a file-cleaning tool. It helps find SEO/PPC opportunities based on search queries and behavior metrics.

The report helps quickly identify:

* which queries bring engaged traffic;
* which phrases show weak engagement;
* which queries appear in both Direct and Organic traffic;
* where there may be scaling potential;
* which keywords should be excluded, reworked, or strengthened.

Instead of manually analyzing large analytics exports, the script automatically creates a structured opportunity report for further SEO and PPC work.

## Who This Report Is For

The report is useful for:

* SEO specialists;
* PPC specialists;
* marketers;
* owners of small websites and ad campaigns;
* contractors who need to quickly analyze client search query exports.

The script does not replace a full SEO/PPC strategy. It provides a first analytical map: what already works, what performs poorly, and where paid and organic search overlap.

## Processing Logic

```text
Analytics export (CSV/XLSX)
→ required-column validation
→ search query and metric analysis
→ high / low quality phrase segmentation
→ Direct and Organic overlap detection
→ XLSX opportunity report export
```

## High Quality Phrase Criteria

Below are the default criteria used to classify phrases as `high quality phrases`:

```text
visitors >= 5
bounce_rate < 0.26
page_depth >= 2
time_on_site >= 10
```

The `high quality phrases` criteria are not fixed and can be adjusted for a specific client or project.

Important: phrase quality in this report is based on behavior metrics, not on sales, CPA, ROI, or conversions. If goal/conversion data is available in the export, the segmentation rules can be expanded.

## Low Quality Phrase Criteria

Low Quality is based on a minimum number of visitors and at least two weak behavior signals.

Default logic:

```text
visitors >= 5
AND at least 2 of these signals:
  bounce_rate >= 0.60
  page_depth < 1.5
  time_on_site < 10
```

This means a phrase is not marked as weak because of one random visit or one weak metric. It is classified as low quality only when there is a minimum amount of data and several visible signs of low engagement.

## Input Data

The script accepts two analytics export files:

1. Paid search report
2. Organic search query report

Supported formats:

* `.csv`
* `.xlsx`

Example structure:

```text
sample_data/input/directkeys.xlsx
sample_data/input/searchkeys.csv
```

Note: this demo is based on the structure of Yandex Metrica exports. If a client has a different column structure or extra service rows, the reading and processing rules need to be adapted.

## Main Fields After Normalization

Inside the script, data is normalized into a common set of fields:

```text
search_phrase
visits
visitors
bounce_rate
page_depth
time_on_site
search_engine
campaign
ad_name
display_condition
```

Some fields may be missing in one of the reports if they apply only to Direct or only to Organic data.

## Required Columns

After normalization, the script checks that all required fields are present before building the report.

If a required field is missing, the script stops with a clear error message, for example:

```text
Missing required columns in Direct report: campaign
```

## Output Data

* Format: `xlsx`
* Contains: 5 sheets in the opportunity report

## Final Report Structure

The final XLSX report contains 5 sheets:

* `Direct_High_Quality` — paid search phrases with strong behavior metrics;
* `Direct_Low_Quality` — paid search phrases with weak engagement signals;
* `Organic_High_Quality` — organic search phrases with strong behavior metrics;
* `Organic_Low_Quality` — organic search phrases with weak engagement signals;
* `Overlap_Direct_Organic` — queries that appear in both Direct and Organic traffic.

## How to Run

1. Install dependencies:

```bash
python -m pip install -r requirements.txt
```

2. Run the script:

```bash
python main.py --direct sample_data/input/directkeys.xlsx --organic sample_data/input/searchkeys.csv --output sample_data/output/search_query_opportunity_report.xlsx
```

3. After the script finishes, check the output file:

```text
sample_data/output/search_query_opportunity_report.xlsx
```

The console output includes the output path and row counts for the Direct, Organic, and overlap report sections.

## What Can Be Adapted for a Client

For a specific client project, the workflow can be adapted by changing:

* input column names and structure;
* thresholds for high / low quality phrases;
* rules for filtering noisy search queries;
* additional metrics;
* sheet names and final report structure;
* XLSX formatting;
* conversion, goal, CPA, cost, or ROI logic if this data is available.

## Limitations

* The demo is based on analytics export files modeled after Yandex Metrica and may require adaptation for other file structures.
* Phrase quality criteria are based on behavior metrics.
* The report does not account for profit, cost per click, CPA, or ROI unless this data is present in the input files.
* If the data volume is too small, phrase-level conclusions may be unstable.
* Before using the workflow for a real client project, segmentation rules should be checked on several sample exports.

## Technologies

* Python
* pandas
* openpyxl
