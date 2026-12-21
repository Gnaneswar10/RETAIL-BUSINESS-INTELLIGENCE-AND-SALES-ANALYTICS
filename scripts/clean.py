"""Reproducible cleaning pipeline: raw Online Retail II -> classified, analysis-ready transaction lines.

Every raw row is kept or dropped for a recorded reason; the counts go to reports/data_quality_report.md.
"""
import json

import pandas as pd

from scripts.config import (CLEAN_PARQUET, EU_COUNTRIES, NON_PRODUCT_CODES, NON_PRODUCT_PREFIXES,
                            OTHER_EUROPE, PROCESSED_DIR, REPORTS_DIR)
from scripts.load_raw import load_raw


def region_for(country: str) -> str:
    if country == "United Kingdom":
        return "United Kingdom"
    if country in EU_COUNTRIES:
        return "European Union"
    if country in OTHER_EUROPE:
        return "Other Europe"
    if country == "Unspecified":
        return "Unspecified"
    return "Rest of World"


def classify(df: pd.DataFrame) -> pd.Series:
    """Label each line: sale, return (cancelled invoice), stock_adjustment, non_product, or bad_debt."""
    code = df["stock_code"].str.upper()
    non_product = code.isin({c.upper() for c in NON_PRODUCT_CODES}) | df["stock_code"].str.startswith(
        tuple(p for p in NON_PRODUCT_PREFIXES))
    kind = pd.Series("sale", index=df.index)
    kind[df["invoice"].str.startswith("C")] = "return"
    # Non-cancelled lines with negative quantity and zero price are warehouse write-offs (damaged, missing...).
    kind[~df["invoice"].str.startswith("C") & (df["quantity"] < 0)] = "stock_adjustment"
    kind[non_product] = "non_product"
    kind[df["invoice"].str.startswith("A")] = "bad_debt"
    return kind


def clean(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    log: dict = {"raw_rows": len(raw), "raw_columns": list(raw.columns)}
    df = raw.rename(columns={"Invoice": "invoice", "StockCode": "stock_code", "Description": "description",
                             "Quantity": "quantity", "InvoiceDate": "invoice_ts", "Price": "unit_price",
                             "Customer ID": "customer_id", "Country": "country"}).copy()
    log["missing_values"] = df.isna().sum().to_dict()

    # Exact duplicates: mostly the 1-9 Dec 2010 overlap between the two source sheets.
    dup_mask = df.duplicated()
    log["exact_duplicates_removed"] = int(dup_mask.sum())
    df = df[~dup_mask]

    for col in ("invoice", "stock_code", "country"):
        df[col] = df[col].astype(str).str.strip()
    df["description"] = df["description"].fillna("").astype(str).str.strip().str.replace(r"\s+", " ", regex=True)
    df["stock_code"] = df["stock_code"].str.upper()

    df["line_type"] = classify(df)
    log["line_type_counts_before_filters"] = df["line_type"].value_counts().to_dict()

    # Zero-price sale lines carry no revenue (giveaways / data-entry rows); drop and record.
    zero_price_sale = (df["line_type"] == "sale") & (df["unit_price"] <= 0)
    log["zero_price_sale_lines_removed"] = int(zero_price_sale.sum())
    df = df[~zero_price_sale]

    # Sanity: sales must have positive qty; returns negative qty.
    bad_sale = (df["line_type"] == "sale") & (df["quantity"] <= 0)
    bad_return = (df["line_type"] == "return") & (df["quantity"] >= 0)
    log["inconsistent_sign_lines_removed"] = int((bad_sale | bad_return).sum())
    df = df[~(bad_sale | bad_return)]

    df["customer_id"] = df["customer_id"].map(lambda x: "" if pd.isna(x) else str(int(x)))
    df["is_registered_customer"] = df["customer_id"] != ""
    df["region"] = df["country"].map(region_for)
    df["line_revenue"] = (df["quantity"] * df["unit_price"]).round(2)
    df["invoice_date"] = df["invoice_ts"].dt.normalize()
    df["invoice_month"] = df["invoice_ts"].dt.to_period("M").dt.to_timestamp()
    df["fiscal_year"] = df["invoice_ts"].dt.year

    # Canonical product name = most frequent description per stock code (descriptions drift over time).
    named = df[df["description"] != ""]
    canon = named.groupby("stock_code")["description"].agg(lambda s: s.value_counts().index[0])
    df["product_name"] = df["stock_code"].map(canon).fillna("UNKNOWN")

    # Outliers: two famous bulk errors (80,995 and 74,215 units) were immediately cancelled; we keep both
    # sides so net revenue is right, and flag them so gross KPIs can exclude them.
    big = df["quantity"].abs() >= 10_000
    df["is_bulk_outlier"] = big
    log["bulk_outlier_lines_flagged"] = int(big.sum())

    log["clean_rows"] = len(df)
    log["line_type_counts"] = df["line_type"].value_counts().to_dict()
    log["date_range"] = [str(df["invoice_ts"].min()), str(df["invoice_ts"].max())]
    log["countries"] = int(df["country"].nunique())
    log["products"] = int(df.loc[df["line_type"] == "sale", "stock_code"].nunique())
    log["registered_customers"] = int(df.loc[df["is_registered_customer"], "customer_id"].nunique())
    log["guest_share_of_sale_lines"] = round(float((~df.loc[df.line_type == "sale", "is_registered_customer"]).mean()), 4)
    cols = ["invoice", "invoice_ts", "invoice_date", "invoice_month", "fiscal_year", "stock_code", "product_name",
            "description", "quantity", "unit_price", "line_revenue", "line_type", "customer_id",
            "is_registered_customer", "country", "region", "is_bulk_outlier"]
    return df[cols].reset_index(drop=True), log


def write_quality_report(log: dict) -> None:
    lines = ["# Data Quality Report", "",
             "Generated by `scripts/clean.py` from the raw UCI Online Retail II workbook.", "",
             "| Check | Result |", "|---|---|",
             f"| Raw rows (both sheets) | {log['raw_rows']:,} |",
             f"| Exact duplicate rows removed | {log['exact_duplicates_removed']:,} |",
             f"| Zero/negative-price sale lines removed | {log['zero_price_sale_lines_removed']:,} |",
             f"| Lines with inconsistent quantity sign removed | {log['inconsistent_sign_lines_removed']:,} |",
             f"| Clean rows | {log['clean_rows']:,} |",
             f"| Bulk-quantity outlier lines flagged (abs qty >= 10,000) | {log['bulk_outlier_lines_flagged']:,} |",
             f"| Date range | {log['date_range'][0]} to {log['date_range'][1]} |",
             f"| Countries | {log['countries']} |",
             f"| Distinct products sold | {log['products']:,} |",
             f"| Registered customers | {log['registered_customers']:,} |",
             f"| Share of sale lines with no customer ID (guest) | {log['guest_share_of_sale_lines']:.1%} |",
             "", "## Missing values in raw data", "", "| Column | Missing |", "|---|---|"]
    lines += [f"| {k} | {v:,} |" for k, v in log["missing_values"].items()]
    lines += ["", "## Line classification (clean data)", "", "| Line type | Rows | Meaning |", "|---|---|---|"]
    meaning = {"sale": "Merchandise sold (positive qty, positive price)",
               "return": "Lines on cancelled invoices (invoice starts with C)",
               "stock_adjustment": "Zero-price negative-qty write-offs (damaged, missing, thrown away)",
               "non_product": "Postage, carriage, fees, manual adjustments, samples, vouchers, tests",
               "bad_debt": "Accounting bad-debt adjustments (invoice starts with A)"}
    lines += [f"| {k} | {v:,} | {meaning.get(k, '')} |" for k, v in log["line_type_counts"].items()]
    lines += ["", "## Decisions", "",
              "- Exact duplicates are removed. Most come from the 1-9 Dec 2010 overlap between the two source sheets.",
              "- Missing customer IDs are kept as guest sales for revenue KPIs and excluded from customer-level analysis.",
              "- Product names are standardised to the most frequent description per stock code.",
              "- Non-merchandise codes are kept but labelled, so product KPIs exclude them and finance totals can include them.",
              "- Bulk outliers (two 74k-81k unit orders cancelled the same day) are flagged, not deleted, so net revenue stays correct.",
              "- Countries are grouped into regions: United Kingdom, European Union, Other Europe, Rest of World, Unspecified."]
    (REPORTS_DIR / "data_quality_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> pd.DataFrame:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    df, log = clean(load_raw())
    df.to_parquet(CLEAN_PARQUET, index=False)
    (PROCESSED_DIR / "cleaning_log.json").write_text(json.dumps(log, indent=2, default=str))
    write_quality_report(log)
    print(json.dumps({k: log[k] for k in ("raw_rows", "clean_rows", "line_type_counts")}, indent=1))
    return df


if __name__ == "__main__":
    main()
