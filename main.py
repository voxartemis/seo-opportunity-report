"""Command-line entrypoint. Legacy --direct/--organic flags remain aliases."""
import argparse
import sys
from pathlib import Path
from zipfile import BadZipFile

from reportkit.core import ReportError, build_report, load_profile
from reportkit.excel import export_report


def main(argv=None):
    parser = argparse.ArgumentParser(description="Normalize, validate and reconcile two CSV/XLSX tables into an Excel report")
    parser.add_argument("--left", "--direct", dest="left", required=True, help="First CSV/XLSX file")
    parser.add_argument("--right", "--organic", dest="right", required=True, help="Second CSV/XLSX file")
    parser.add_argument("--profile", default=str(Path(__file__).parent / "profiles/analytics.json"), help="JSON schema, column mappings and aggregation rules")
    parser.add_argument("--output", default="reports/report.xlsx")
    args = parser.parse_args(argv)
    try:
        if Path(args.output).resolve() in {Path(args.left).resolve(), Path(args.right).resolve()}:
            raise ReportError("Output must not overwrite an input file")
        profile = load_profile(args.profile)
        tables = build_report(args.left, args.right, profile)
        export_report(tables, args.output)
    except (ReportError, OSError, BadZipFile) as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1
    print(f"[OK] Report created: {args.output}")
    for item in tables["Summary"].to_dict("records"):
        print(f"{item['metric']}: {item['value']}")
    if len(tables["Issues"]):
        print("[WARNING] Some input rows were rejected. See Issues for row numbers and reasons.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
