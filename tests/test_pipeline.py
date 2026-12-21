"""Tests for cleaning rules (synthetic fixtures) and for consistency of the produced outputs."""
import json
import sqlite3
from pathlib import Path

import pandas as pd
import pytest

from scripts.clean import classify, clean, region_for
from scripts.config import CLEAN_PARQUET, POWERBI_DIR, REPORTS_DIR, SQL_DIR, SQL_RESULTS_DIR

ROOT = Path(__file__).resolve().parents[1]


def raw_fixture() -> pd.DataFrame:
    rows = [
        ("500001", "85123A", "WHITE HANGING HEART", 6, "2010-01-04 10:00", 2.55, 17850.0, "United Kingdom"),
        ("500001", "85123A", "WHITE HANGING HEART", 6, "2010-01-04 10:00", 2.55, 17850.0, "United Kingdom"),  # dup
        ("C500002", "85123A", "WHITE HANGING HEART", -2, "2010-01-05 11:00", 2.55, 17850.0, "United Kingdom"),
        ("500003", "POST", "POSTAGE", 1, "2010-01-06 12:00", 18.0, 12345.0, "France"),
        ("500004", "22423", "damaged", -10, "2010-01-07 09:00", 0.0, None, "United Kingdom"),
        ("500005", "22423", "REGENCY CAKESTAND", 2, "2010-01-08 09:00", 0.0, None, "United Kingdom"),  # zero price
        ("A500006", "B", "Adjust bad debt", 1, "2010-01-09 09:00", -100.0, None, "United Kingdom"),
        ("500007", "22423", "REGENCY CAKESTAND 3 TIER", 1, "2010-01-10 09:00", 12.75, None, "Norway"),
    ]
    df = pd.DataFrame(rows, columns=["Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price",
                                     "Customer ID", "Country"])
    df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"])
    return df


def test_clean_rules_on_fixture():
    df, log = clean(raw_fixture())
    assert log["exact_duplicates_removed"] == 1
    assert log["zero_price_sale_lines_removed"] == 1
    types = df.set_index("invoice")["line_type"].to_dict()
    assert types == {"500001": "sale", "C500002": "return", "500003": "non_product", "500004": "stock_adjustment",
                     "A500006": "bad_debt", "500007": "sale"}
    assert df.loc[df.invoice == "500001", "line_revenue"].item() == pytest.approx(15.30)
    guest = df[df.invoice == "500007"].iloc[0]
    assert guest.customer_id == "" and not guest.is_registered_customer and guest.region == "Other Europe"
    # product name standardised to the most frequent description per stock code
    assert df.loc[df.stock_code == "22423", "product_name"].nunique() == 1


def test_region_mapping():
    assert region_for("United Kingdom") == "United Kingdom"
    assert region_for("EIRE") == "European Union"
    assert region_for("Switzerland") == "Other Europe"
    assert region_for("USA") == "Rest of World"
    assert region_for("Unspecified") == "Unspecified"


def test_classify_cancellation_overrides_sale():
    df = pd.DataFrame({"invoice": ["C1", "2"], "stock_code": ["X", "X"], "quantity": [-1, 1]})
    assert classify(df).tolist() == ["return", "sale"]


# ---- output checks (run after the pipeline) ----
needs_outputs = pytest.mark.skipif(not CLEAN_PARQUET.exists(), reason="run the pipeline first")


@needs_outputs
def test_clean_data_integrity():
    df = pd.read_parquet(CLEAN_PARQUET)
    assert not df.duplicated().any()
    sales = df[df.line_type == "sale"]
    assert (sales.quantity > 0).all() and (sales.unit_price > 0).all()
    assert (df.loc[df.line_type == "return", "quantity"] < 0).all()
    assert df.invoice_ts.min() >= pd.Timestamp("2009-12-01") and df.invoice_ts.max() < pd.Timestamp("2011-12-10")
    log = json.loads((CLEAN_PARQUET.parent / "cleaning_log.json").read_text())
    assert log["raw_rows"] - log["exact_duplicates_removed"] - log["zero_price_sale_lines_removed"] \
        - log["inconsistent_sign_lines_removed"] == log["clean_rows"] == len(df)


@needs_outputs
def test_sql_kpis_match_pandas():
    df = pd.read_parquet(CLEAN_PARQUET)
    kpi = pd.read_csv(SQL_RESULTS_DIR / "01_kpi_overview.csv").iloc[0]
    sales, returns = df[df.line_type == "sale"], df[df.line_type == "return"]
    assert kpi.gross_sales == pytest.approx(sales.line_revenue.sum(), abs=0.01)
    assert kpi.returns_value == pytest.approx(-returns.line_revenue.sum(), abs=0.01)
    assert kpi.net_sales == pytest.approx(kpi.gross_sales - kpi.returns_value, abs=0.01)
    assert kpi.orders == sales.invoice.nunique()
    assert kpi.registered_customers == sales.loc[sales.customer_id != "", "customer_id"].nunique()


@needs_outputs
def test_sql_results_consistent():
    monthly = pd.read_csv(SQL_RESULTS_DIR / "02_monthly_trend.csv")
    kpi = pd.read_csv(SQL_RESULTS_DIR / "01_kpi_overview.csv").iloc[0]
    countries = pd.read_csv(SQL_RESULTS_DIR / "04_region_country.csv")
    deciles = pd.read_csv(SQL_RESULTS_DIR / "08_customer_segments.csv")
    abc = pd.read_csv(SQL_RESULTS_DIR / "06_product_abc_pareto.csv")
    assert monthly.net_sales.sum() == pytest.approx(kpi.net_sales, abs=1)
    assert countries.net_sales.sum() == pytest.approx(kpi.net_sales, abs=1)
    assert countries.share_pct.sum() == pytest.approx(100, abs=0.1)
    assert deciles.cum_share_pct.iloc[-1] == pytest.approx(100, abs=0.1)
    assert list(abc.abc_class) == ["A", "B", "C"] and abc.share_of_sales_pct.sum() == pytest.approx(100, abs=0.2)
    assert len(monthly) == 25


@needs_outputs
def test_every_sql_file_runs():
    con = sqlite3.connect(CLEAN_PARQUET.parent / "retail.db")
    for path in sorted(SQL_DIR.glob("[0-9][0-9]_*.sql")):
        if not path.name.startswith("00_"):
            assert len(pd.read_sql_query(path.read_text(), con)) > 0, path.name
    con.close()


@needs_outputs
def test_star_schema_keys():
    fact = pd.read_csv(POWERBI_DIR / "fact_sales.csv", usecols=["date", "stock_code", "customer_key", "country"],
                       dtype=str)
    for dim, key, fk in [("dim_date", "date", "date"), ("dim_product", "stock_code", "stock_code"),
                         ("dim_customer", "customer_key", "customer_key"), ("dim_geography", "country", "country")]:
        d = pd.read_csv(POWERBI_DIR / f"{dim}.csv", usecols=[key], dtype=str)[key]
        assert d.is_unique, dim
        assert d.str.upper().is_unique, f"{dim} keys must be case-insensitively unique for Power BI"
        assert fact[fk].isin(set(d)).all(), f"orphan keys in fact_sales.{fk}"


@needs_outputs
def test_excel_dashboard_matches_sql():
    openpyxl = pytest.importorskip("openpyxl")
    path = ROOT / "excel" / "Retail_Sales_Analysis.xlsx"
    if not path.exists():
        pytest.skip("workbook not built")
    wb = openpyxl.load_workbook(path, data_only=True)
    d = wb["Dashboard"]
    kpi = pd.read_csv(SQL_RESULTS_DIR / "01_kpi_overview.csv").iloc[0]
    assert d["C7"].value == pytest.approx(kpi.gross_sales, abs=0.01)
    assert d["C9"].value == pytest.approx(kpi.net_sales, abs=0.01)
    assert d["C11"].value == kpi.orders
    for name in ("Products", "Customers", "Data_Monthly", "Dashboard"):
        bad = [v for row in wb[name].iter_rows(values_only=True) for v in row if isinstance(v, str) and v.startswith("#")]
        assert not bad, f"formula errors on {name}"


def test_powerbi_model_definition():
    model = json.loads((ROOT / "dashboards/powerbi/RetailSalesAnalytics.SemanticModel/model.bim").read_text("utf-8"))
    tables = {t["name"]: t for t in model["model"]["tables"]}
    assert set(tables) == {"fact_sales", "dim_date", "dim_product", "dim_customer", "dim_geography", "metric",
                           "loyalty_stage"}
    assert len(model["model"]["relationships"]) == 4
    measures = {m["name"] for m in tables["fact_sales"]["measures"]}
    assert {"Net Sales", "Return Rate", "Net Sales YoY %", "Repeat Customer Rate"} <= measures
    defn = ROOT / "dashboards/powerbi/RetailSalesAnalytics.Report/definition/pages"
    order = json.loads((defn / "pages.json").read_text("utf-8"))["pageOrder"]
    assert [json.loads((defn / p / "page.json").read_text("utf-8"))["displayName"] for p in order] == [
        "Overview", "Sales", "Products", "Customers"]
    columns = {(t, c["name"]) for t, tb in tables.items() for c in tb["columns"]}
    # every field a visual references must exist in the model
    for vf in defn.glob("*/visuals/*/visual.json"):
        for role in json.loads(vf.read_text("utf-8"))["visual"].get("query", {}).get("queryState", {}).values():
            for proj in role["projections"]:
                f = proj["field"]
                if "Measure" in f:
                    assert f["Measure"]["Property"] in measures, vf
                else:
                    assert (f["Column"]["Expression"]["SourceRef"]["Entity"], f["Column"]["Property"]) in columns, vf


@needs_outputs
def test_powerbi_validation_passed():
    p = REPORTS_DIR / "powerbi_validation.md"
    if not p.exists():
        pytest.skip("run scripts.validate_powerbi with Power BI Desktop open")
    assert "| NO |" not in p.read_text(encoding="utf-8")
