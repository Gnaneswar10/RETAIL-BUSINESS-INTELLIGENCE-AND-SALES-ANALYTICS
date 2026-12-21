# Power BI Dashboard Guide

## Files

| File | Purpose |
|---|---|
| `dashboards/powerbi/RetailSalesAnalytics.pbit` | Power BI template: model, DAX measures and 4 report pages. Open this. |
| `dashboards/powerbi/RetailSalesAnalytics.pbip` + `.SemanticModel/` + `.Report/` | Same content as a Power BI Project (source-control friendly; needs the PBIP preview feature in older Desktop versions) |
| `dashboards/powerbi/measures.dax` | All DAX measures in one readable file |
| `scripts/build_powerbi.py` | Generates all of the above from code |
| `scripts/validate_powerbi.py` | Deploys the model to the Power BI Desktop engine, refreshes it and checks every KPI against SQL |

## Open it

1. Run `python run_pipeline.py` so `data/processed/powerbi/*.csv` exist.
2. Open `RetailSalesAnalytics.pbit` in Power BI Desktop. When asked for **DataFolder**, keep the pre-filled path or
   point it to your own `data/processed/powerbi` folder, then click **Load**.
3. Save as `RetailSalesAnalytics.pbix` if you want a single file.

## Data model (star schema)

`fact_sales` (1.03M invoice lines) joins many-to-one to `dim_date`, `dim_product`, `dim_customer` and
`dim_geography`. `dim_date` is marked as the date table, so time-intelligence measures work.

## Measures (display folders)

- **Sales:** Gross Sales, Returns, Net Sales, Return Rate, Orders, Avg Order Value, Units Sold, Share of Net Sales
- **Time intelligence:** Net Sales LY, Net Sales YoY %, Net Sales YTD, Net Sales 3M Rolling Avg
- **Customers:** Customers, Repeat Customers, Repeat Customer Rate, Sales per Customer, Guest Sales Share
- **Products:** Products Sold, Product Rank
- **Inventory:** Units Written Off

## Pages

| Page | Question it answers | Visuals |
|---|---|---|
| Executive Overview | How is the business doing? | 6 KPI cards, monthly net sales with 3-month rolling average, region split, comparable 12-month periods |
| Sales Performance | When and where do we sell? | Month x year seasonality, country ranking, country scorecard table, orders by weekday |
| Product Performance | Which products matter and where does value leak? | Product ranking, price-band mix, returns-by-product table, ABC slicer, written-off units |
| Customer Analysis | Who are our customers? | Value segments, buyer types, decile chart, top-customer table |

Every page has Period, Region and Country slicers; visuals cross-filter each other.

## Validation status

`reports/powerbi_validation.md`: after refresh, the model holds 1,030,470 fact rows, and Gross Sales, Returns, Net
Sales, Orders, AOV, Units, Customers and both period totals equal the SQL results exactly.

The report pages are generated from code. Automated checks confirm every visual references a field or measure that
exists in the model; a visual check of the rendered pages in Power BI Desktop (and screenshots for this README) is
still to be done, see `reports/completion_report.md`.
