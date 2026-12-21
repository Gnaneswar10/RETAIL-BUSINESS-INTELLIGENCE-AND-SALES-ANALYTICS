"""Exploratory analysis: builds report figures and a metrics file from the cleaned data and SQL results."""
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from scripts.config import CLEAN_PARQUET, FIGURES_DIR, REPORTS_DIR, SQL_RESULTS_DIR  # noqa: E402

# Validated categorical palette (dataviz reference instance), light surface.
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
SEQ = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]

plt.rcParams.update({
    "figure.dpi": 110, "savefig.dpi": 150, "font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": INK2,
    "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlecolor": INK, "axes.titlelocation": "left",
})


def sql(name: str) -> pd.DataFrame:
    return pd.read_csv(SQL_RESULTS_DIR / f"{name}.csv")


def gbp(x, _=None) -> str:
    return f"£{x/1e6:.1f}M" if abs(x) >= 1e6 else f"£{x/1e3:.0f}k"


def save(fig, name: str) -> None:
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / name, facecolor="white")
    plt.close(fig)


def fig_monthly_trend():
    m = sql("02_monthly_trend")
    m["invoice_month"] = pd.to_datetime(m["invoice_month"])
    full = m[m.is_partial_month == 0]
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.plot(full.invoice_month, full.net_sales, color=BLUE, lw=2, marker="o", ms=4)
    part = m[m.is_partial_month == 1]
    ax.plot(part.invoice_month, part.net_sales, color=BLUE, marker="o", ms=6, mfc="white", lw=0)
    ax.annotate("Dec 2011: 9 days only", (part.invoice_month.iloc[0], part.net_sales.iloc[0]),
                xytext=(-120, -5), textcoords="offset points", color=INK2, fontsize=9)
    for _, r in full.loc[full.net_sales.nlargest(2).index].iterrows():
        ax.annotate(gbp(r.net_sales), (r.invoice_month, r.net_sales), xytext=(0, 8), textcoords="offset points",
                    ha="center", color=INK, fontsize=9)
    ax.yaxis.set_major_formatter(gbp)
    ax.set_ylim(0, m.net_sales.max() * 1.15)
    ax.set_title("Net sales by month: Sep-Nov peak every year")
    save(fig, "01_monthly_net_sales.png")


def fig_yoy():
    y = sql("03_yoy_comparison")
    labels = ["Dec", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov"]
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.plot(labels, y.p1_net_sales, color=BLUE, lw=2, marker="o", ms=4, label="Dec 2009 - Nov 2010")
    ax.plot(labels, y.p2_net_sales, color=ORANGE, lw=2, marker="o", ms=4, label="Dec 2010 - Nov 2011")
    ax.yaxis.set_major_formatter(gbp)
    ax.set_ylim(0, y[["p1_net_sales", "p2_net_sales"]].max().max() * 1.12)
    ax.legend(frameon=False, loc="upper left")
    ax.set_title("Year over year: flat overall, weaker spring, stronger summer and September")
    save(fig, "02_yoy_monthly.png")


def fig_countries():
    c = sql("04_region_country")
    top = c[c.country != "United Kingdom"].head(12).iloc[::-1]
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.barh(top.country, top.net_sales, color=BLUE, height=0.6)
    for y, v in enumerate(top.net_sales):
        ax.text(v, y, f" {gbp(v)}", va="center", color=INK, fontsize=9)
    ax.xaxis.set_major_formatter(gbp)
    ax.grid(axis="y", visible=False)
    uk = c[c.country == "United Kingdom"].iloc[0]
    ax.set_title(f"Top international markets (UK excluded: {gbp(uk.net_sales)}, {uk.share_pct:.0f}% of net sales)")
    save(fig, "03_top_international_markets.png")


def fig_products():
    p = sql("05_top_products").head(15).iloc[::-1]
    fig, ax = plt.subplots(figsize=(9, 6))
    ax.barh(p.product_name.str.title(), p.net_sales, color=BLUE, height=0.6)
    for y, v in enumerate(p.net_sales):
        ax.text(v, y, f" {gbp(v)}", va="center", color=INK, fontsize=9)
    ax.xaxis.set_major_formatter(gbp)
    ax.grid(axis="y", visible=False)
    ax.set_title("Top 15 products by net sales")
    save(fig, "04_top_products.png")


def fig_customer_deciles():
    d = sql("08_customer_segments")
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.bar(d.decile.astype(str), d.share_pct, color=BLUE, width=0.6)
    for x, v in enumerate(d.share_pct):
        ax.text(x, v + 1, f"{v:.1f}%", ha="center", color=INK, fontsize=9)
    ax.set_xlabel("Customer decile (1 = top 10% by net sales)")
    ax.set_ylabel("Share of registered-customer sales (%)")
    ax.grid(axis="x", visible=False)
    ax.set_title("Revenue concentration: the top 10% of customers bring 63% of sales")
    save(fig, "05_customer_deciles.png")


def fig_heatmap():
    h = sql("10_weekday_hour")
    order = [1, 2, 3, 4, 5, 6, 0]  # Mon..Sun
    names = dict(zip(h.weekday_no, h.weekday))
    piv = h.pivot_table(index="weekday_no", columns="hour", values="orders", fill_value=0)
    piv = piv.reindex([o for o in order if o in piv.index])
    fig, ax = plt.subplots(figsize=(10, 3.4))
    from matplotlib.colors import LinearSegmentedColormap
    im = ax.imshow(piv.values, aspect="auto", cmap=LinearSegmentedColormap.from_list("seq", SEQ))
    ax.set_xticks(range(len(piv.columns)), [f"{c}:00" for c in piv.columns], fontsize=8)
    ax.set_yticks(range(len(piv.index)), [names[i] for i in piv.index])
    ax.grid(False)
    fig.colorbar(im, ax=ax, label="Orders", shrink=0.9)
    ax.set_title("Orders by weekday and hour: weekday business hours, peak around noon, almost no Saturday orders")
    save(fig, "06_weekday_hour_heatmap.png")


def fig_order_bands():
    o = sql("13_order_size")
    x = range(len(o))
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.bar([i - 0.17 for i in x], o.share_of_orders_pct, width=0.32, color=BLUE, label="Share of orders")
    ax.bar([i + 0.17 for i in x], o.share_of_sales_pct, width=0.32, color=ORANGE, label="Share of sales")
    ax.set_xticks(list(x), ["< £100", "£100-250", "£250-500", "£500-1k", "£1k+"])
    ax.set_ylabel("%")
    ax.legend(frameon=False)
    ax.grid(axis="x", visible=False)
    ax.set_title("Orders over £1k are 9% of orders but 44% of sales")
    save(fig, "07_order_size_mix.png")


def fig_writeoffs():
    w = sql("11_stock_writeoffs")
    w["invoice_month"] = pd.to_datetime(w["invoice_month"])
    fig, ax = plt.subplots(figsize=(10, 3.6))
    ax.bar(w.invoice_month, w.units_written_off, width=20, color=BLUE)
    ax.set_ylabel("Units written off")
    ax.grid(axis="x", visible=False)
    ax.set_title("Stock write-offs (damaged, missing, unsaleable) by month")
    save(fig, "08_stock_writeoffs.png")


def fig_new_vs_returning():
    n = sql("09_new_vs_returning")
    n["order_month"] = pd.to_datetime(n["order_month"])
    n = n[n.order_month < "2011-12-01"]
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.plot(n.order_month, n.returning_customer_sales, color=BLUE, lw=2, label="Returning customers")
    ax.plot(n.order_month, n.new_customer_sales, color=ORANGE, lw=2, label="New customers")
    ax.yaxis.set_major_formatter(gbp)
    ax.legend(frameon=False, loc="upper left")
    ax.set_title("Sales from new vs returning registered customers")
    save(fig, "09_new_vs_returning.png")


def metrics() -> dict:
    df = pd.read_parquet(CLEAN_PARQUET)
    merch = df[df.line_type.isin(["sale", "return"])]
    k = sql("01_kpi_overview").iloc[0].to_dict()
    y = sql("03_yoy_comparison")
    p1, p2 = y.p1_net_sales.sum(), y.p2_net_sales.sum()
    q4_months = y[y.month_no.isin([9, 10, 11])]
    c = sql("04_region_country")
    d = sql("08_customer_segments")
    abc = sql("06_product_abc_pareto").set_index("abc_class")
    o = sql("13_order_size").set_index("order_band")
    w = sql("11_stock_writeoffs")
    registered = merch[merch.customer_id != ""]
    guest_share = 1 - registered.line_revenue.sum() / merch.line_revenue.sum()
    cust_orders = df[(df.line_type == "sale") & (df.customer_id != "")].groupby("customer_id").invoice.nunique()
    return {
        "kpis": k,
        "period_net_sales": {"P1_Dec09_Nov10": round(p1, 2), "P2_Dec10_Nov11": round(p2, 2),
                             "yoy_growth_pct": round(100 * (p2 - p1) / p1, 2)},
        "sep_nov_share_of_P2_pct": round(100 * q4_months.p2_net_sales.sum() / p2, 1),
        "uk_share_pct": float(c.loc[c.country == "United Kingdom", "share_pct"].iloc[0]),
        "international_net_sales": round(float(c.loc[c.country != "United Kingdom", "net_sales"].sum()), 2),
        "top_decile_customer_share_pct": float(d.loc[0, "share_pct"]),
        "bottom_half_customer_share_pct": round(float(d.loc[5:, "share_pct"].sum()), 1),
        "repeat_customer_rate_pct": round(100 * (cust_orders > 1).mean(), 1),
        "guest_share_of_net_sales_pct": round(100 * guest_share, 1),
        "abc_A_products": int(abc.loc["A", "products"]), "abc_A_share_of_products_pct": float(abc.loc["A", "share_of_products_pct"]),
        "orders_over_1k_share_of_orders_pct": float(o.loc["5: 1k+", "share_of_orders_pct"]),
        "orders_over_1k_share_of_sales_pct": float(o.loc["5: 1k+", "share_of_sales_pct"]),
        "writeoff_units_total": int(w.units_written_off.sum()),
        "writeoff_est_value_total": round(float(w.est_value_at_avg_sale_price.sum()), 2),
    }


def main() -> dict:
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    for f in (fig_monthly_trend, fig_yoy, fig_countries, fig_products, fig_customer_deciles, fig_heatmap,
              fig_order_bands, fig_writeoffs, fig_new_vs_returning):
        f()
    m = metrics()
    (REPORTS_DIR / "metrics.json").write_text(json.dumps(m, indent=2))
    print(json.dumps(m, indent=1))
    return m


if __name__ == "__main__":
    main()
