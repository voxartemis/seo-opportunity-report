import pandas as pd
from pathlib import Path
import argparse
# import numpy as np

DIRECT_HEADER_ROWS = {
    ".xlsx": 4,
    ".csv": 0,
    }

ORGANIC_HEADER_ROWS = {
    ".xlsx": 4,
    ".csv": 0,
    }

def parse_args():
    parser = argparse.ArgumentParser(
        description="Generate search query quality report from Yandex.Metrika exports"
    )

    parser.add_argument(
        "--direct",
        required=True,
        help="Path to Direct report file (.csv or .xlsx)"
    )

    parser.add_argument(
        "--organic",
        required=True,
        help="Path to organic search queries report file (.csv or .xlsx)"
    )

    parser.add_argument(
        "--output",
        default="output/search_query_quality_report.xlsx",
        help="Path to output Excel report"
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
        return pd.read_csv(path, header = header_row)
    
    raise ValueError(
        f"Unsupported file format: {suffix}. Script works with .xlsx or .csv only"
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

    return organic_report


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
            index=False
        )

        direct_low_quality.to_excel(
            writer,
            sheet_name="Direct_Low_Quality",
            index=False
        )

        organic_high_quality.to_excel(
            writer,
            sheet_name="Organic_High_Quality",
            index=False
        )

        organic_low_quality.to_excel(
            writer,
            sheet_name="Organic_Low_Quality",
            index=False
        )

        overlap_direct_organic.to_excel(
            writer,
            sheet_name="Overlap_Direct_Organic",
            index=False
        )

def main():

    args = parse_args()

    direct_report = load_direct_report(args.direct)
    organic_report = load_organic_report(args.organic)

    #direct_df = pd.read_excel("directkeys.xlsx", header=4)
    #direct_df = direct_df[~direct_df.iloc[:, 0].astype(str).str.contains("Итого", na=False)]
    #organic_df = pd.read_csv("searchkeys.csv")

    # direct_report = direct_df.rename(columns={ 
    # "Поисковая фраза (Директ)": "search_phrase",
    # "Визиты": "visits",
    # "Посетители": "visitors",
    # "Отказы": "bounce_rate",
    # "Глубина просмотра": "page_depth",
    # "Время на сайте": "time_on_site",
    # "Кампания Яндекс Директа": "campaign",
    # "Объявление Яндекс Директа": "ad_name",
    # "Условие показа объявления": "display_condition",
    # })



    new_order_direct = [
    "search_phrase",
    "visits",
    "visitors",
    "bounce_rate",
    "page_depth",
    "time_on_site",
    "campaign",
    "ad_name",
    "display_condition"
    ]

    direct_report = direct_report[new_order_direct]

    direct_report = direct_report[
    ~(direct_report["search_phrase"] == "Не определено")
    ]

    direct_report["search_phrase"] = (
    direct_report["search_phrase"]
    .str.lower()
    .str.strip()
    )

    direct_report = direct_report.dropna(
    subset=[
        "visits",
        "visitors",
        "page_depth",
        "time_on_site",
    ]   
    )

    direct_report["time_on_site"] =  (
    pd.to_timedelta(direct_report["time_on_site"], errors="coerce")
    .dt.total_seconds()
    )

    # direct_report.describe()

    # organic_report = organic_df.rename(columns={
    # "Поисковая фраза": "search_phrase",
    # "Поисковая система": "search_engine",
    # "Визиты": "visits",
    # "Посетители": "visitors",
    # "Отказы": "bounce_rate",
    # "Глубина просмотра": "page_depth",
    # "Время на сайте": "time_on_site",
    # })

    new_order_organic = [
    "search_phrase",
    "visits",
    "visitors",
    "bounce_rate",
    "page_depth",
    "time_on_site",
    "search_engine",
    ]

    organic_report = organic_report[new_order_organic]

    organic_report["search_phrase"] = (
    organic_report["search_phrase"]
    .str.lower()
    .str.replace(r"[^a-zA-Zа-яА-ЯёЁ0-9 \"'«»!+\-—/: ]", "", regex=True)
    .str.replace(r"\s+", " ", regex=True)
    .str.strip()
    .replace("", pd.NA)
    )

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

    organic_report["time_on_site"] =  (
    pd.to_timedelta(organic_report["time_on_site"], errors="coerce")
    .dt.total_seconds()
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
    how="inner"
    )

    # with pd.ExcelWriter("output/search_query_quality_report.xlsx", engine="openpyxl") as writer:
    #     direct_high_quality.to_excel(writer, sheet_name="Direct_High_Quality", index=False)
    #     direct_low_quality.to_excel(writer, sheet_name="Direct_Low_Quality", index=False)
    #     organic_high_quality.to_excel(writer, sheet_name="Organic_High_Quality", index=False)
    #     organic_low_quality.to_excel(writer, sheet_name="Organic_Low_Quality", index=False)
    #     overlap_direct_organic.to_excel(writer, sheet_name="Overlap_Direct_Organic", index=False)
    #     print("File has been generated at /output")

    # print(organic_report.head())

    export_report("output/search_query_quality_report.xlsx", direct_high_quality, direct_low_quality, organic_high_quality, organic_low_quality, overlap_direct_organic)

    print("job finished")

main()