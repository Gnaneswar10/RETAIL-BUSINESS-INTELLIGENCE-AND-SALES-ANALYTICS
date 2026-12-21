"""Shared paths and constants for the retail BI project."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
RAW_XLSX = RAW_DIR / "online_retail_II.xlsx"
RAW_CACHE = RAW_DIR / "online_retail_ii_raw.parquet"
CLEAN_PARQUET = PROCESSED_DIR / "sales_clean.parquet"
SQLITE_DB = PROCESSED_DIR / "retail.db"
POWERBI_DIR = PROCESSED_DIR / "powerbi"
SQL_DIR = ROOT / "sql"
REPORTS_DIR = ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"
SQL_RESULTS_DIR = REPORTS_DIR / "sql_results"
EXCEL_DIR = ROOT / "excel"

DATASET_URL = "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"

# Stock codes that are not merchandise (postage, fees, manual adjustments, samples, tests).
NON_PRODUCT_CODES = {
    "POST", "DOT", "C2", "M", "D", "S", "B", "CRUK", "BANK CHARGES", "AMAZONFEE",
    "ADJUST", "ADJUST2", "PADS", "TEST001", "TEST002", "SP1002",
}
NON_PRODUCT_PREFIXES = ("GIFT_", "DCGS", "gift_")

EU_COUNTRIES = {
    "Austria", "Belgium", "Cyprus", "Czech Republic", "Denmark", "EIRE", "Finland", "France",
    "Germany", "Greece", "Italy", "Lithuania", "Malta", "Netherlands", "Poland", "Portugal",
    "Spain", "Sweden", "European Community",
}
OTHER_EUROPE = {"Norway", "Switzerland", "Iceland", "Channel Islands"}
