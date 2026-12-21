"""Build the star-schema tables used by Power BI and the Excel workbook (data/processed/powerbi/*.csv)."""
import pandas as pd

from scripts.config import CLEAN_PARQUET, POWERBI_DIR

GUEST = "GUEST"


def build_model(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    df = df.copy()
    df["customer_key"] = df["customer_id"].where(df["customer_id"] != "", GUEST)

    df["hour"] = df["invoice_ts"].dt.hour
    fact = df[["invoice", "invoice_date", "hour", "stock_code", "customer_key", "country", "line_type",
               "quantity", "unit_price", "line_revenue", "is_bulk_outlier"]].rename(columns={"invoice_date": "date"})

    dates = pd.date_range(df["invoice_date"].min(), df["invoice_date"].max(), freq="D")
    dim_date = pd.DataFrame({"date": dates})
    dim_date["year"] = dim_date.date.dt.year
    dim_date["quarter"] = "Q" + dim_date.date.dt.quarter.astype(str)
    dim_date["month_no"] = dim_date.date.dt.month
    dim_date["month_name"] = dim_date.date.dt.strftime("%b")
    dim_date["month_start"] = dim_date.date.dt.to_period("M").dt.to_timestamp()
    dim_date["year_month"] = dim_date.date.dt.strftime("%Y-%m")
    dim_date["weekday_no"] = dim_date.date.dt.day_of_week + 1  # 1 = Monday
    dim_date["weekday"] = dim_date.date.dt.strftime("%a")
    # Comparable 12-month periods (Dec-Nov); Dec 2011 is only 9 days and is labelled partial.
    dim_date["period"] = pd.cut(dim_date.date, [pd.Timestamp("2009-11-30"), pd.Timestamp("2010-11-30"),
                                                pd.Timestamp("2011-11-30"), pd.Timestamp("2011-12-31")],
                                labels=["P1 Dec09-Nov10", "P2 Dec10-Nov11", "Dec 2011 (partial)"]).astype(str)

    merch = df[df.line_type.isin(["sale", "return"])]
    sales = df[df.line_type == "sale"]
    prod = merch.groupby("stock_code").agg(net_sales=("line_revenue", "sum")).join(
        sales.groupby("stock_code").agg(units=("quantity", "sum"), gross=("line_revenue", "sum")))
    prod["avg_unit_price"] = (prod.gross / prod.units).round(2)
    prod = prod.sort_values("net_sales", ascending=False)
    pos = prod.net_sales.clip(lower=0)
    cum = pos.cumsum() / pos.sum()
    prod["abc_class"] = pd.cut(cum, [-1, 0.80, 0.95, 2], labels=["A", "B", "C"]).astype(str)
    prod.loc[prod.net_sales <= 0, "abc_class"] = "C"
    prod["price_band"] = pd.cut(prod.avg_unit_price, [-1, 1, 2, 5, 10, 1e9],
                                labels=["< £1", "£1-2", "£2-5", "£5-10", "£10+"], right=False).astype(str)
    names = df.drop_duplicates("stock_code").set_index("stock_code")["product_name"]
    types = df.groupby("stock_code")["line_type"].agg(lambda s: "Non-merchandise" if (s == "non_product").all()
                                                      else "Merchandise")
    dim_product = pd.DataFrame({"stock_code": names.index, "product_name": names.values})
    dim_product["product_type"] = dim_product.stock_code.map(types)
    dim_product = dim_product.merge(prod[["abc_class", "price_band", "avg_unit_price"]], left_on="stock_code",
                                    right_index=True, how="left")
    dim_product["abc_class"] = dim_product.abc_class.fillna("n/a")
    dim_product["price_band"] = dim_product.price_band.fillna("n/a")
    bands = ["< £1", "£1-2", "£2-5", "£5-10", "£10+", "n/a"]
    dim_product["price_band_no"] = dim_product.price_band.map({b: i for i, b in enumerate(bands, 1)})
    dim_product = dim_product[["stock_code", "product_name", "product_type", "abc_class", "price_band",
                               "price_band_no", "avg_unit_price"]]

    reg = merch[merch.customer_key != GUEST]
    cust = reg.groupby("customer_key").agg(net_sales=("line_revenue", "sum"))
    first = sales[sales.customer_key != GUEST].groupby("customer_key").agg(
        first_order_date=("invoice_date", "min"), last_order_date=("invoice_date", "max"), orders=("invoice", "nunique"))
    home = df[df.customer_key != GUEST].groupby("customer_key")["country"].agg(lambda s: s.value_counts().index[0])
    # base on every registered key in the fact table (some customers only bought postage/fees)
    cust = home.rename("home_country").to_frame().join(cust).join(first)
    cust["net_sales"] = cust.net_sales.fillna(0)
    cust["orders"] = cust.orders.fillna(0).astype(int)
    cust["decile"] = pd.qcut(cust.net_sales.rank(method="first", ascending=False), 10, labels=range(1, 11)).astype(int)
    cust["value_segment"] = pd.cut(cust.decile, [0, 1, 2, 5, 10], labels=["Top 10%", "Next 10%", "Middle 30%",
                                                                          "Bottom 50%"]).astype(str)
    cust["buyer_type"] = cust.orders.map(lambda n: "Repeat" if n > 1 else ("One-time" if n == 1 else "No merchandise order"))
    cust["first_order_month"] = cust.first_order_date.dt.to_period("M").dt.to_timestamp()
    dim_customer = cust.reset_index().rename(columns={"index": "customer_key"})[
        ["customer_key", "home_country", "first_order_month", "orders", "decile", "value_segment", "buyer_type"]]
    guest = pd.DataFrame([{"customer_key": GUEST, "home_country": "Various", "orders": 0, "decile": 0,
                           "value_segment": "Guest (no ID)", "buyer_type": "Guest"}])
    dim_customer = pd.concat([dim_customer, guest], ignore_index=True)

    from scripts.clean import region_for
    countries = sorted(df.country.unique())
    dim_geography = pd.DataFrame({"country": countries, "region": [region_for(c) for c in countries]})

    return {"fact_sales": fact, "dim_date": dim_date, "dim_product": dim_product,
            "dim_customer": dim_customer, "dim_geography": dim_geography}


def main() -> dict[str, pd.DataFrame]:
    POWERBI_DIR.mkdir(parents=True, exist_ok=True)
    tables = build_model(pd.read_parquet(CLEAN_PARQUET))
    for name, t in tables.items():
        t.to_csv(POWERBI_DIR / f"{name}.csv", index=False, date_format="%Y-%m-%d")
        print(name, t.shape)
    return tables


if __name__ == "__main__":
    main()
