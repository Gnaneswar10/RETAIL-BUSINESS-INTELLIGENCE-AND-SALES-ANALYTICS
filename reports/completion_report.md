# Project 1 Completion Report

Date: 2026-12-21

## Deliverables

| Area | Files | Status |
|---|---|---|
| Data acquisition | `scripts/load_raw.py`, `data/README.md` | Done: downloads from UCI, license CC BY 4.0 verified on the UCI page |
| Cleaning | `scripts/clean.py`, `reports/data_quality_report.md`, `docs/data_dictionary.md` | Done |
| SQL | `sql/00-13`, `scripts/run_sql.py`, `reports/sql_results/*.csv` | Done: 13 business queries |
| Python EDA | `scripts/eda.py`, `reports/figures/` (9 charts), `reports/metrics.json`, `notebooks/01_eda_walkthrough.ipynb` | Done, notebook executed |
| Excel | `excel/Retail_Sales_Analysis.xlsx`, `scripts/build_excel.py` | Done: dashboard, 4 PivotTables, slicer, Power Query, 2 charts |
| Power BI | `dashboards/powerbi/` (.pbit, .pbip, measures.dax), `scripts/build_powerbi.py`, `scripts/validate_powerbi.py` | Model and DAX validated; page rendering not yet visually checked |
| Report | `reports/business_report.md` | Done |
| Tests | `tests/test_pipeline.py`, `reports/test_results.md` | 11/11 passing |
| Pipeline | `run_pipeline.py` | Done |

## Validated outputs

- Cleaning row counts reconcile: raw 1,067,371 - duplicates 34,335 - zero-price 2,566 = 1,030,470 clean rows.
- SQL KPIs equal independent pandas calculations (gross, returns, net, orders, customers).
- Monthly, country and decile results sum to the KPI totals.
- Excel dashboard values equal SQL; no formula errors on any data sheet.
- Power BI model refreshed in the Power BI Desktop engine: 1,030,470 fact rows; 9 DAX checks equal SQL exactly.
- Star-schema keys unique (case-insensitive) and no orphan fact keys.

## Remaining manual tasks

1. Open `dashboards/powerbi/RetailSalesAnalytics.pbit` in Power BI Desktop, click Load, check the 4 pages render
   and look right, then save as `RetailSalesAnalytics.pbix`. (Power BI Desktop on this machine did not open files
   passed on the command line, so this could not be automated.)
2. Export one screenshot per Power BI page to `reports/figures/powerbi_*.png` and add them to the README.
3. Optional: pin the GitHub repository on your profile.

## Notes on the environment

WPS Office has taken over Excel's COM registration on this PC, so `build_excel.py` launches `EXCEL.EXE` directly
and attaches through the Running Object Table.
