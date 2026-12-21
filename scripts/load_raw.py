"""Download (if missing) and load the UCI Online Retail II dataset, caching both sheets to parquet."""
import urllib.request
import zipfile

import pandas as pd

from scripts.config import DATASET_URL, RAW_CACHE, RAW_DIR, RAW_XLSX


def download_if_missing() -> None:
    if RAW_XLSX.exists():
        return
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    zip_path = RAW_DIR / "online_retail_ii.zip"
    print(f"Downloading {DATASET_URL} ...")
    urllib.request.urlretrieve(DATASET_URL, zip_path)
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(RAW_DIR)


def load_raw() -> pd.DataFrame:
    """Return the raw transactions from both workbook sheets (2009-10 and 2010-11)."""
    if RAW_CACHE.exists():
        return pd.read_parquet(RAW_CACHE)
    download_if_missing()
    sheets = pd.read_excel(RAW_XLSX, sheet_name=None,
                           dtype={"Invoice": str, "StockCode": str, "Description": str})
    df = pd.concat(sheets.values(), ignore_index=True)
    df.to_parquet(RAW_CACHE, index=False)
    return df


if __name__ == "__main__":
    print(load_raw().shape)
