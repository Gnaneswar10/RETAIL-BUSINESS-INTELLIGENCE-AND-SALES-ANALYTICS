# Data Dictionary

## Raw source (UCI Online Retail II, both sheets)

| Column | Type | Description |
|---|---|---|
| Invoice | text | 6-digit invoice number. Prefix `C` = cancellation; prefix `A` = bad-debt adjustment |
| StockCode | text | 5-digit product code, sometimes with a letter suffix. Non-numeric codes (POST, M, D, DOT, ...) are not merchandise |
| Description | text | Product name (4,382 missing; free-text notes on write-off lines) |
| Quantity | integer | Units per line (negative on cancellations and write-offs) |
| InvoiceDate | datetime | Invoice date and time |
| Price | decimal | Unit price in GBP |
| Customer ID | decimal | 5-digit customer number (243,007 missing = guest checkouts) |
| Country | text | Customer's country of residence |

## Cleaned table `sales_clean.parquet` / SQLite `sales`

| Column | Type | Description |
|---|---|---|
| invoice | text | Invoice number |
| invoice_ts | datetime | Invoice timestamp |
| invoice_date | date | Invoice date (time removed) |
| invoice_month | date | First day of the invoice month |
| fiscal_year | integer | Calendar year of the invoice |
| stock_code | text | Upper-cased product code |
| product_name | text | Standardised name: most frequent description per stock code |
| description | text | Original description, whitespace-normalised |
| quantity | integer | Units (negative on returns and write-offs) |
| unit_price | decimal | Unit price in GBP |
| line_revenue | decimal | quantity x unit_price, rounded to pence |
| line_type | text | `sale`, `return`, `stock_adjustment`, `non_product`, `bad_debt` (see data quality report) |
| customer_id | text | Customer number, empty string for guests |
| is_registered_customer | boolean | True when a customer ID exists |
| country | text | Customer country |
| region | text | United Kingdom, European Union, Other Europe, Rest of World, Unspecified |
| is_bulk_outlier | boolean | abs(quantity) >= 10,000 (two bulk orders cancelled the same day, plus their write-offs) |

## Star schema (Power BI, `data/processed/powerbi/`)

**fact_sales** (1,030,470 rows, grain = invoice line): invoice, date, hour, stock_code, customer_key (`GUEST` when
missing), country, line_type, quantity, unit_price, line_revenue, is_bulk_outlier.

**dim_date** (739 rows, one per day): date, year, quarter, month_no, month_name, month_start, year_month,
weekday_no (1 = Monday), weekday, period (`P1 Dec09-Nov10`, `P2 Dec10-Nov11`, `Dec 2011 (partial)`).

**dim_product** (5,074 rows): stock_code, product_name, product_type (Merchandise / Non-merchandise), abc_class
(A = first 80% of net sales, B = next 15%, C = rest), price_band (by average selling price), avg_unit_price.

**dim_customer** (5,942 rows incl. `GUEST`): customer_key, home_country (most frequent country), first_order_month,
orders, decile (1 = top 10% by net sales), value_segment (Top 10%, Next 10%, Middle 30%, Bottom 50%, Guest),
buyer_type (Repeat, One-time, No merchandise order, Guest).

**dim_geography** (43 rows): country, region.

Relationships: fact_sales many-to-one to each dimension on date, stock_code, customer_key and country
(single direction).

## Metric definitions

| Metric | Definition |
|---|---|
| Gross sales | Sum of line_revenue on `sale` lines |
| Returns | Absolute value of line_revenue on `return` lines (cancelled invoices) |
| Net sales | Gross sales minus returns (merchandise only; postage, fees and bad debt excluded) |
| Return rate | Returns / gross sales |
| Orders | Distinct invoices with at least one sale line |
| Average order value (AOV) | Gross sales / orders |
| Customers | Distinct registered customer IDs with at least one sale |
| Repeat customer | Registered customer with more than one order |
| Comparable periods | P1 = Dec 2009 to Nov 2010, P2 = Dec 2010 to Nov 2011 (Dec 2011 has only 9 days) |
| Stock write-off value | ESTIMATE: written-off units x the product's average selling price (no cost data exists) |
