# Profile contract

Profiles describe bounded tabular transformations. Start from `profiles/reconciliation.json` to avoid analytics-specific fields.

```json
{
  "title": "Compare totals",
  "left": {
    "columns": {
      "key": ["Артикул", "item"],
      "quantity": ["Количество", "quantity"]
    }
  },
  "right": {
    "columns": {
      "key": ["Код", "item"],
      "quantity": ["Штук", "quantity"]
    }
  },
  "metrics": {
    "quantity": {"type": "count", "aggregate": "sum"}
  }
}
```

Each side maps `key` and every metric to a nonempty array of input aliases. Header matching is case-sensitive after trimming surrounding whitespace. Every required field must resolve to exactly one column. Extra columns are ignored. Aliases cannot be shared by multiple fields.

CSV settings live next to `columns`: `"encoding": "cp1251"`, `"delimiter": ";"`. Defaults are UTF-8 BOM aware and delimiter detection (comma/semicolon/tab). Prefer an explicit delimiter for files with service rows or irregular preambles. XLSX reads the first worksheet. Header lookup is limited to the first 25 records/rows.

Metric names: lowercase ASCII identifiers. Types: `number`, `count`, `rate`, `duration`. All require finite non-negative input. Counts must be integers; numbers use a space grouping separator and comma/dot decimal separator. Mixed comma-and-dot thousands notation is intentionally rejected.

Aggregation: `sum`, or `weighted_mean` with a `weight` naming a count metric. No implicit unweighted averages. Every invalid metric rejects the entire source row. Weighted means with zero total weight are empty. Counts are parsed as floating-point numbers; this tool is not for financial-grade exact decimal accounting or integer counts exceeding floating-point precision.

Optional `excluded_keys` uses the same normalization as input keys.

Optional segments are evaluated in order; the first matching rule wins. Each rule has a `name`, an `all` list, and optionally an `any` list and `min_any`. Conditions are `[metric, operator, numeric_threshold]`; operators are `>=`, `>`, `<=`, `<`, `==`. Conditions are applied to grouped values, never partial raw rows. Unmatched groups receive `Unclassified`. Missing weighted metrics do not satisfy conditions.

The report records the profile assumptions, metrics and segmentation definitions on `Rules`. Modifying the profile affects future runs; previously generated workbooks are not updated automatically.
