# Data

Raw and processed data are not committed (raw workbook is 45 MB; processed files are regenerated).

| Item | Value |
|---|---|
| Dataset | Online Retail II |
| Publisher | UCI Machine Learning Repository |
| Creator | Daqing Chen (2012) |
| DOI | https://doi.org/10.24432/C5CG6D |
| Page | https://archive.ics.uci.edu/dataset/502/online+retail+ii |
| Download | https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip |
| License | Creative Commons Attribution 4.0 International (CC BY 4.0) |
| Coverage | 1 Dec 2009 to 9 Dec 2011, 1,067,371 transaction lines |
| Business | UK-based, registered, non-store online retailer of all-occasion giftware; many customers are wholesalers |

`python run_pipeline.py` downloads the zip into `data/raw/` if it is missing (`scripts/load_raw.py`) and caches both
workbook sheets to parquet so later runs take seconds.

Generated files in `data/processed/`:

- `sales_clean.parquet`: cleaned, classified transaction lines
- `cleaning_log.json`: row counts for every cleaning rule
- `retail.db`: SQLite database used by the SQL queries
- `powerbi/*.csv`: star-schema tables for Power BI (`fact_sales`, `dim_date`, `dim_product`, `dim_customer`, `dim_geography`)
