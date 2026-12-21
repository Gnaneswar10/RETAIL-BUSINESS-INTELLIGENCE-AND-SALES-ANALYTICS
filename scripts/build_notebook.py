"""Build and execute notebooks/01_eda_walkthrough.ipynb (run from the project root after run_pipeline.py)."""
import nbformat as nbf
from nbclient import NotebookClient
md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [
md("# Retail BI: EDA walkthrough\nUCI Online Retail II (CC BY 4.0). This notebook reads the cleaned data produced by `scripts/clean.py` and the SQL results from `scripts/run_sql.py`, and reproduces the key checks behind the report. Run `python run_pipeline.py` first."),
code("import os, sys\nos.chdir('..'); sys.path.insert(0, '.')\nimport pandas as pd\npd.set_option('display.width', 140)\ndf = pd.read_parquet('data/processed/sales_clean.parquet')\ndf.shape, df.invoice_ts.min(), df.invoice_ts.max()"),
md("## 1. Data quality: line types after cleaning"),
code("df.groupby('line_type').agg(rows=('invoice','size'), revenue=('line_revenue','sum')).round(0)"),
code("df[['quantity','unit_price','line_revenue']].describe().round(2)"),
md("Missing customer IDs (guest checkouts) are kept for revenue KPIs:"),
code("sales = df[df.line_type == 'sale']\n(sales.customer_id == '').mean().round(3)"),
md("## 2. Headline KPIs (SQL) cross-checked with pandas"),
code("kpi = pd.read_csv('reports/sql_results/01_kpi_overview.csv').T\nkpi.columns = ['sql']\nkpi.loc['gross_sales', 'pandas'] = sales.line_revenue.sum().round(2)\nkpi.loc['orders', 'pandas'] = sales.invoice.nunique()\nkpi"),
md("## 3. Trend and seasonality"),
code("m = pd.read_csv('reports/sql_results/02_monthly_trend.csv')\nm['month_no'] = pd.to_datetime(m.invoice_month).dt.month\nfull = m[m.is_partial_month == 0]\nfull.groupby('month_no').net_sales.mean().round(0).to_frame('avg_net_sales')"),
code("from IPython.display import Image\nImage('reports/figures/01_monthly_net_sales.png', width=800)"),
code("y = pd.read_csv('reports/sql_results/03_yoy_comparison.csv')\nprint('P1', y.p1_net_sales.sum().round(0), 'P2', y.p2_net_sales.sum().round(0), 'growth %', round(100*(y.p2_net_sales.sum()/y.p1_net_sales.sum()-1), 2))\ny"),
md("## 4. Markets"),
code("pd.read_csv('reports/sql_results/04_region_country.csv').head(10)"),
md("## 5. Products: Pareto (ABC) and returns"),
code("pd.read_csv('reports/sql_results/06_product_abc_pareto.csv')"),
code("pd.read_csv('reports/sql_results/07_product_returns.csv').head(8)"),
md("The two largest return lines are single bulk orders (80,995 and 74,215 units) cancelled the same day. Excluding them, the underlying return rate is:"),
code("mm = df[df.line_type.isin(['sale','return']) & ~df.is_bulk_outlier]\nround(-mm[mm.line_type=='return'].line_revenue.sum() / mm[mm.line_type=='sale'].line_revenue.sum(), 4)"),
md("## 6. Customers: concentration and repeat behaviour"),
code("pd.read_csv('reports/sql_results/08_customer_segments.csv')"),
code("orders_per_customer = sales[sales.customer_id != ''].groupby('customer_id').invoice.nunique()\norders_per_customer.describe().round(1), (orders_per_customer > 1).mean().round(3)"),
md("## 7. Order size mix and timing"),
code("pd.read_csv('reports/sql_results/13_order_size.csv')"),
code("Image('reports/figures/06_weekday_hour_heatmap.png', width=800)"),
md("## 8. Inventory signal: stock write-offs\nWrite-off lines carry no price; value below is an **estimate** at each product's average selling price, so it overstates cost."),
code("w = pd.read_csv('reports/sql_results/11_stock_writeoffs.csv')\nw[['units_written_off','est_value_at_avg_sale_price']].sum()"),
]
nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}})
NotebookClient(nb, timeout=300, kernel_name="python3", resources={"metadata": {"path": "notebooks"}}).execute()
nbf.write(nb, "notebooks/01_eda_walkthrough.ipynb")
print("ok")
