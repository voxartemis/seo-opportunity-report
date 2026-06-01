import pandas as pd
# import numpy as np

def main():

    direct_df = pd.read_excel("directkeys.xlsx", header=4)
    direct_df = direct_df[~direct_df.iloc[:, 0].astype(str).str.contains("Итого", na=False)]
    metrika_df = pd.read_csv("searchkeys.csv")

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

    metrika_report = metrika_df.rename(columns={
    "Поисковая фраза": "search_phrase",
    "Поисковая система": "search_engine",
    "Визиты": "visits",
    "Посетители": "visitors",
    "Отказы": "bounce_rate",
    "Глубина просмотра": "page_depth",
    "Время на сайте": "time_on_site",
    })

    new_order_metrika = [
    "search_phrase",
    "visits",
    "visitors",
    "bounce_rate",
    "page_depth",
    "time_on_site",
    "search_engine",
    ]

    metrika_report = metrika_report[new_order_metrika]

    metrika_report["search_phrase"] = (
    metrika_report["search_phrase"]
    .str.lower()
    .str.replace(r"[^a-zA-Zа-яА-ЯёЁ0-9 \"'«»!+\-—/: ]", "", regex=True)
    .str.replace(r"\s+", " ", regex=True)
    .str.strip()
    .replace("", pd.NA)
    )

    metrika_report = metrika_report.dropna(
    subset=[
        "visits",
        "visitors",
        "page_depth",
        "time_on_site",
        "search_engine",
        "search_phrase",
        ]
    )

    metrika_report["time_on_site"] =  (
    pd.to_timedelta(metrika_report["time_on_site"], errors="coerce")
    .dt.total_seconds()
    )   

    print(metrika_report.head())
    print("- script ended")

main()