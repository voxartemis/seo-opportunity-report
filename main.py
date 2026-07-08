import argparse
from pathlib import Path

import pandas as pd

DIRECT_HEADER_ROWS = {
    ".xlsx": 4,
    ".csv": 0,
}

ORGANIC_HEADER_ROWS = {
    ".xlsx": 4,
    ".csv": 0,
}

DIRECT_REQUIRED_COLUMNS = [
    "search_phrase",
    "visits",
    "visitors",
    "bounce_rate",
    "page_depth",
    "time_on_site",
    "campaign",
    "ad_name",
    "display_condition",
]

ORGANIC_REQUIRED_COLUMNS = [
    "search_phrase",
    "visits",
    "visitors",
    "bounce_rate",
    "page_depth",
    "time_on_site",
    "search_engine",
]


def parse_args():
    parser = argparse.ArgumentParser(
        description="Generate search query quality report from Yandex.Metrika exports"
    )

    parser.add_argument(
        "--direct",
        required=True,
        help="Path to Direct report file (.csv or .xlsx)",
    )

    parser.add_argument(
        "--organic",
        required=True,
        help="Path to organic search queries report file (.csv or .xlsx)",
    )

    parser.add_argument(
        "--output",
        default="reports/search_query_quality_report.xlsx",
        help="Path to output Excel report",
    )

    return parser.parse_args()


def read_report_file(file_path, header_row=0):
    path = Path(file_path)
    suffix = path.suffix.lower()

    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    if suffix == ".xlsx":
        return pd.read_excel(path, header=header_row)

    if suffix == ".csv":
        return pd.read_csv(path, header=header_row)

    raise ValueError(
        f"Unsupported file format: {suffix}. Script works with .xlsx or .csv only"
    )


def validate_required_columns(df, required_columns, report_name):
    missing_columns = [column for column in required_columns if column not in df.columns]

    if missing_columns:
        raise ValueError(
            f"Missing required columns in {report_name}: {', '.join(missing_columns)}"
        )


def load_direct_report(file_path):
    path = Path(file_path)
    header_row = DIRECT_HEADER_ROWS.get(path.suffix.lower(), 0)

    direct_df = read_report_file(path, header_row=header_row)

    direct_report = direct_df.rename(columns={
        "Поисковая фраза (Директ)": "search_phrase",
        "Визиты": "visits",
        "Посетители": "visitors",
        "Отказы": "bounce_rate",
        "Глубина просмотра": "page_depth",
        "Время на сайте": "time_on_site",
        "Кампания Яндекс Директа": "campaign",
        "Объявление Яндекс Директа": "ad_name",
        "Условие показа объявления": "display_condition",
    })

    validate_required_columns(direct_report, DIRECT_REQUIRED_COLUMNS, "Direct report")

    return direct_report


def load_organic_report(file_path):
    path = Path(file_path)
    header_row = ORGANIC_HEADER_ROWS.get(path.suffix.lower(), 0)

    organic_df = read_report_file(path, header_row=header_row)

    organic_report = organic_df.rename(columns={
        "Поисковая фраза": "search_phrase",
        "Поисковая система": "search_engine",
        "Визиты": "visits",
        "Посетители": "visitors",
        "Отказы": "bounce_rate",
        "Глубина просмотра": "page_depth",
        "Время на сайте": "time_on_site",
    })

    validate_required_columns(organic_report, ORGANIC_REQUIRED_COLUMNS, "Organic report")

    return organic_report


def convert_time_on_site(df):
    df = df.copy()

    df["time_on_site"] = (
        pd.to_timedelta(df["time_on_site"], errors="coerce")
        .dt.total_seconds()
    )

    return df


def split_quality_segments(df):
    enough_data = df["visitors"] >= 5

    high_quality = df[
        enough_data
        & (df["bounce_rate"] < 0.26)
        & (df["page_depth"] >= 2)
        & (df["time_on_site"] >= 10)
    ].copy()

    bad_signals_count = (
        (df["bounce_rate"] >= 0.60).astype(int)
        + (df["page_depth"] < 1.5).astype(int)
        + (df["time_on_site"] < 10).astype(int)
    )

    low_quality = df[
        enough_data
        & (bad_signals_count >= 2)
    ].copy()

    return high_quality, low_quality


def aggregate_by_search_phrase(df):
    return (
        df.groupby("search_phrase", as_index=False)
        .agg({
            "visits": "sum",
            "visitors": "sum",
            "bounce_rate": "mean",
            "page_depth": "mean",
            "time_on_site": "mean",
        })
    )


def export_report(
    output_path,
    direct_high_quality,
    direct_low_quality,
    organic_high_quality,
    organic_low_quality,
    overlap_direct_organic,
):
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        direct_high_quality.to_excel(
            writer,
            sheet_name="Direct_High_Quality",
            index=False,
        )

        direct_low_quality.to_excel(
            writer,
            sheet_name="Direct_Low_Quality",
            index=False,
        )

        organic_high_quality.to_excel(
            writer,
            sheet_name="Organic_High_Quality",
            index=False,
        )

        organic_low_quality.to_excel(
            writer,
            sheet_name="Organic_Low_Quality",
            index=False,
        )

        overlap_direct_organic.to_excel(
            writer,
            sheet_name="Overlap_Direct_Organic",
            index=False,
        )


def main():
    args = parse_args()

    direct_report = load_direct_report(args.direct)
    organic_report = load_organic_report(args.organic)

    direct_rows_loaded = len(direct_report)
    organic_rows_loaded = len(organic_report)

    direct_report = direct_report[DIRECT_REQUIRED_COLUMNS]

    direct_report = direct_report[
        ~(direct_report["search_phrase"] == "Не определено")
    ]

    direct_report["search_phrase"] = (
        direct_report["search_phrase"]
        .str.lower()
        .str.strip()
    )

    direct_report = convert_time_on_site(direct_report)

    direct_report = direct_report.dropna(
        subset=[
            "visits",
            "visitors",
            "page_depth",
            "time_on_site",
        ]
    )

    organic_report = organic_report[ORGANIC_REQUIRED_COLUMNS]

    organic_report["search_phrase"] = (
        organic_report["search_phrase"]
        .str.lower()
        .str.replace(r"[^a-zA-Zа-яА-ЯёЁ0-9 \"'«»!+\-—/: ]", "", regex=True)
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
        .replace("", pd.NA)
    )

    organic_report = convert_time_on_site(organic_report)

    organic_report = organic_report.dropna(
        subset=[
            "visits",
            "visitors",
            "page_depth",
            "time_on_site",
            "search_engine",
            "search_phrase",
        ]
    )

    direct_high_quality, direct_low_quality = split_quality_segments(direct_report)
    organic_high_quality, organic_low_quality = split_quality_segments(organic_report)

    direct_by_phrase = aggregate_by_search_phrase(direct_report).rename(columns={
        "visits": "direct_visits",
        "visitors": "direct_visitors",
        "bounce_rate": "direct_bounce_rate",
        "page_depth": "direct_page_depth",
        "time_on_site": "direct_time_on_site",
    })

    organic_by_phrase = aggregate_by_search_phrase(organic_report).rename(columns={
        "visits": "organic_visits",
        "visitors": "organic_visitors",
        "bounce_rate": "organic_bounce_rate",
        "page_depth": "organic_page_depth",
        "time_on_site": "organic_time_on_site",
    })

    overlap_direct_organic = direct_by_phrase.merge(
        organic_by_phrase,
        on="search_phrase",
        how="inner",
    )

    export_report(
        args.output,
        direct_high_quality,
        direct_low_quality,
        organic_high_quality,
        organic_low_quality,
        overlap_direct_organic,
    )

    print("[OK] Search query opportunity report created")
    print(f"Output file: {Path(args.output)}")
    print(f"Direct rows: {direct_rows_loaded} loaded -> {len(direct_report)} used")
    print(f"Organic rows: {organic_rows_loaded} loaded -> {len(organic_report)} used")
    print(f"Direct high quality rows: {len(direct_high_quality)}")
    print(f"Direct low quality rows: {len(direct_low_quality)}")
    print(f"Organic high quality rows: {len(organic_high_quality)}")
    print(f"Organic low quality rows: {len(organic_low_quality)}")
    print(f"Overlap rows: {len(overlap_direct_organic)}")


if __name__ == "__main__":
    try:
        main()
    except (FileNotFoundError, ValueError) as error:
        print(f"[ERROR] {error}")
        raise SystemExit(1)
