"""Pure parsing, validation and aggregation; no domain-specific column names."""
from __future__ import annotations

import csv
import json
import math
import re
import unicodedata
from datetime import time, timedelta
from pathlib import Path

import pandas as pd


class ReportError(ValueError):
    """An actionable input/configuration error."""


def normalize_key(value):
    if value is None or pd.isna(value):
        return ""
    return " ".join(unicodedata.normalize("NFKC", str(value)).casefold().split())


def number(value):
    if isinstance(value, bool) or value is None or pd.isna(value):
        raise ValueError("expected a finite number")
    text = re.sub(r"[\s\u00a0\u202f]", "", str(value)).replace(",", ".")
    try:
        result = float(text)
    except (ValueError, TypeError) as exc:
        raise ValueError("expected a number, e.g. 1250.50 or 1 250,50") from exc
    if not math.isfinite(result):
        raise ValueError("number must be finite")
    return result


def parse_value(value, kind):
    if kind == "duration":
        if isinstance(value, time):
            result = value.hour * 3600 + value.minute * 60 + value.second + value.microsecond / 1e6
        elif isinstance(value, timedelta):
            result = value.total_seconds()
        elif isinstance(value, str) and ":" in value:
            match = re.fullmatch(r"\s*(\d+):([0-5]\d):([0-5]\d(?:[.,]\d+)?)\s*", value)
            if not match:
                raise ValueError("expected seconds or HH:MM:SS")
            result = int(match[1]) * 3600 + int(match[2]) * 60 + float(match[3].replace(",", "."))
        else:
            result = number(value)  # Numeric durations are seconds, never nanoseconds.
    elif kind == "rate":
        explicit_percent = isinstance(value, str) and value.strip().endswith("%")
        result = number(value.strip()[:-1] if explicit_percent else value)
        if explicit_percent:
            result /= 100
        if not 0 <= result <= 1:
            raise ValueError("expected a fraction 0..1 or an explicit percentage such as 25%")
    else:
        result = number(value)
    if result < 0:
        raise ValueError("negative values are not allowed")
    if kind == "count" and not result.is_integer():
        raise ValueError("expected a non-negative integer")
    return result


def load_profile(path):
    try:
        profile = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise ReportError(f"Cannot read profile: {exc}") from exc
    if not isinstance(profile, dict):
        raise ReportError("Profile must be a JSON object")
    metrics = profile.get("metrics")
    if not isinstance(metrics, dict) or not metrics:
        raise ReportError("Profile needs non-empty metrics")
    reserved = {"key", "source_row", "source_rows", "original_key", "segment"}
    for name, spec in metrics.items():
        if name in reserved or not re.fullmatch(r"[a-z][a-z0-9_]*", name):
            raise ReportError(f"Invalid metric name: {name}")
        if not isinstance(spec, dict) or spec.get("type") not in {"number", "count", "rate", "duration"}:
            raise ReportError(f"Invalid type for metric: {name}")
        if spec.get("aggregate") not in {"sum", "weighted_mean"}:
            raise ReportError(f"Invalid aggregation for metric: {name}")
        if spec["aggregate"] == "weighted_mean":
            weight = spec.get("weight")
            if weight not in metrics or not isinstance(metrics[weight], dict) or metrics[weight].get("type") != "count":
                raise ReportError(f"Metric {name} needs a count metric as weight")
    for side in ("left", "right"):
        config = profile.get(side, {})
        if not isinstance(config, dict):
            raise ReportError(f"{side} must be a configuration object")
        columns = config.get("columns", {})
        if not isinstance(columns, dict):
            raise ReportError(f"{side}.columns must be an object")
        if set(columns) != {"key", *metrics}:
            raise ReportError(f"{side}.columns must map key and every metric exactly once")
        all_aliases = []
        for aliases in columns.values():
            if not isinstance(aliases, list) or not aliases or any(not isinstance(a, str) or not a.strip() for a in aliases):
                raise ReportError(f"Invalid aliases in {side}.columns")
            all_aliases.extend(a.strip() for a in aliases)
        if len(all_aliases) != len(set(all_aliases)):
            raise ReportError(f"Column aliases must be unique within {side}")
    if not isinstance(profile.get("segments", []), list):
        raise ReportError("segments must be a list")
    if not isinstance(profile.get("excluded_keys", []), list):
        raise ReportError("excluded_keys must be a list")
    for rule in profile.get("segments", []):
        if not isinstance(rule, dict) or not isinstance(rule.get("name"), str):
            raise ReportError("Each segment needs a name")
        for field in ("all", "any"):
            conditions = rule.get(field, [])
            if not isinstance(conditions, list):
                raise ReportError("Segment conditions must be lists")
            for c in conditions:
                if not isinstance(c, list) or len(c) != 3 or c[0] not in metrics or c[1] not in {">=", ">", "<=", "<", "=="} or not isinstance(c[2], (int, float)) or not math.isfinite(c[2]):
                    raise ReportError(f"Invalid condition in {rule['name']}")
        n = rule.get("min_any", 1)
        if not isinstance(n, int) or n < 1 or (rule.get("any") and n > len(rule["any"])):
            raise ReportError("min_any must be a positive count of any conditions")
    return profile


def read_table(path, config):
    """Detect the header within the first 25 records; preserve record/sheet row numbers."""
    path = Path(path)
    if not path.is_file():
        raise ReportError(f"File not found: {path}")
    if path.suffix.lower() not in {".csv", ".xlsx"}:
        raise ReportError("Supported input formats: .csv and .xlsx")
    try:
        if path.suffix.lower() == ".xlsx":
            raw = pd.read_excel(path, header=None, dtype=object, keep_default_na=False)
        else:
            text = path.read_text(encoding=config.get("encoding", "utf-8-sig"))
            delimiter = config.get("delimiter")
            if delimiter is None:
                try:
                    delimiter = csv.Sniffer().sniff(text[:65536], delimiters=",;\t").delimiter
                except csv.Error:
                    delimiter = ","
            if delimiter not in {",", ";", "\t"}:
                raise ReportError("CSV delimiter must be comma, semicolon or tab")
            records = list(csv.reader(text.splitlines(keepends=True), delimiter=delimiter, strict=True))
            raw = pd.DataFrame(records).fillna("")
    except (OSError, ValueError, UnicodeError, csv.Error, ImportError) as exc:
        raise ReportError(f"Cannot read {path.name}: {exc}") from exc
    if raw.empty:
        raise ReportError(f"{path.name}: empty file")
    mapping = config["columns"]
    best_missing = list(mapping)
    for idx in range(min(25, len(raw))):
        names = [str(x).strip() for x in raw.iloc[idx].tolist()]
        missing = [field for field, aliases in mapping.items() if not set(names).intersection(aliases)]
        if len(missing) < len(best_missing):
            best_missing = missing
        if missing:
            continue
        positions = {}
        for field, aliases in mapping.items():
            matches = [i for i, n in enumerate(names) if n in aliases]
            if len(matches) != 1:
                raise ReportError(f"{path.name}: ambiguous column mapping for {field}")
            positions[field] = matches[0]
        data = raw.iloc[idx + 1:].copy()
        result = pd.DataFrame({field: data.iloc[:, col] for field, col in positions.items()})
        result.insert(0, "source_row", data.index + 1)
        return result.reset_index(drop=True)
    raise ReportError(f"{path.name}: header not found in first 25 rows; missing columns: {', '.join(best_missing)}")


def normalize_table(raw, profile, side):
    valid, issues = [], []
    excluded = {normalize_key(x) for x in profile.get("excluded_keys", [])}
    for row in raw.to_dict("records"):
        if all(v is None or pd.isna(v) or str(v).strip() == "" for k, v in row.items() if k != "source_row"):
            continue
        key = normalize_key(row["key"])
        original = str(row["key"])
        problems = []
        if not key or key in excluded:
            problems.append(("key", "empty or excluded key"))
        parsed = {}
        for name, spec in profile["metrics"].items():
            try:
                parsed[name] = parse_value(row[name], spec["type"])
            except (TypeError, ValueError) as exc:
                problems.append((name, str(exc)))
        for field, message in problems:
            issues.append({"source": side, "source_row": row["source_row"], "field": field, "value": str(row.get(field, "")), "reason": message})
        if not problems:
            valid.append({"source_row": row["source_row"], "original_key": original, "key": key, **parsed})
    return pd.DataFrame(valid, columns=["source_row", "original_key", "key", *profile["metrics"]]), issues


def aggregate(data, profile):
    rows = []
    for key, group in data.groupby("key", sort=True):
        row = {"key": key, "source_rows": len(group)}
        for name, spec in profile["metrics"].items():
            if spec["aggregate"] == "sum":
                row[name] = group[name].sum()
            else:
                weights = group[spec["weight"]]
                row[name] = (group[name] * weights).sum() / weights.sum() if weights.sum() else float("nan")
        rows.append(row)
    result = pd.DataFrame(rows, columns=["key", "source_rows", *profile["metrics"]])
    if profile.get("segments"):
        result["segment"] = [classify(row, profile["segments"]) for row in rows]
    return result


def classify(row, rules):
    def meets(condition):
        field, op, threshold = condition
        value = row[field]
        if not math.isfinite(value):
            return False
        return {">=": value >= threshold, ">": value > threshold, "<=": value <= threshold, "<": value < threshold, "==": value == threshold}[op]
    for rule in rules:
        if all(meets(c) for c in rule.get("all", [])) and (not rule.get("any") or sum(meets(c) for c in rule["any"]) >= rule.get("min_any", 1)):
            return rule["name"]
    return "Unclassified"


def build_report(left_path, right_path, profile):
    tables, aggregated, stats, problems = {}, {}, [], []
    for side, path in [("left", left_path), ("right", right_path)]:
        raw = read_table(path, profile[side])
        clean, issues = normalize_table(raw, profile, side)
        grouped = aggregate(clean, profile)
        tables[side.title() + "_clean"] = clean
        tables[side.title() + "_grouped"] = grouped
        aggregated[side] = grouped
        problems.extend(issues)
        rejected = len({r["source_row"] for r in issues})
        stats.extend([
            {"metric": side + "_loaded_rows", "value": len(raw)},
            {"metric": side + "_valid_rows", "value": len(clean)},
            {"metric": side + "_rejected_rows", "value": rejected},
            {"metric": side + "_blank_rows", "value": len(raw) - len(clean) - rejected},
            {"metric": side + "_unique_keys", "value": len(grouped)},
        ])
    left, right = aggregated["left"], aggregated["right"]
    matched = left.merge(right, on="key", how="inner", suffixes=("_left", "_right"), validate="one_to_one")
    for name in profile["metrics"]:
        matched[name + "_delta"] = matched[name + "_right"] - matched[name + "_left"]
    tables["Matched"] = matched
    tables["Only_left"] = left[~left.key.isin(right.key)]
    tables["Only_right"] = right[~right.key.isin(left.key)]
    tables["Issues"] = pd.DataFrame(problems, columns=["source", "source_row", "field", "value", "reason"])
    stats.append({"metric": "matched_keys", "value": len(matched)})
    summary = pd.DataFrame(stats)
    rules = [{"setting": "profile", "value": profile.get("title", "Custom profile")}, {"setting": "notes", "value": profile.get("notes", "")}, {"setting": "duration", "value": "Numeric values are seconds; HH:MM:SS also accepted"}, {"setting": "rate", "value": "0..1 fractions or explicit percent; bare 25 is rejected"}, {"setting": "key", "value": "NFKC + casefold + collapsed whitespace; punctuation preserved"}, {"setting": "metrics", "value": json.dumps(profile["metrics"], ensure_ascii=False)}, {"setting": "segments", "value": json.dumps(profile.get("segments", []), ensure_ascii=False)}]
    return {"Summary": summary, "Rules": pd.DataFrame(rules), **tables}
