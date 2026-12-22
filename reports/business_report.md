# Retail Business Intelligence and Sales Analytics: Findings Report

**Data:** UCI Online Retail II (Chen, 2012, CC BY 4.0), 1.07M transaction lines from a UK-based online giftware
retailer, 1 Dec 2009 to 9 Dec 2011. All values in GBP. Every number below is produced by the scripts in this
repository (`reports/metrics.json`, `reports/sql_results/`). Nothing is simulated.

## 1. Business problem

Management wants to know where revenue comes from, how it is trending, which products and customers matter
most, where value leaks out (returns, write-offs), and what to do next. The analysis answers 13 business questions
(one SQL file each in `sql/`).

## 2. Method

1. **Cleaning** (`scripts/clean.py`): 34,335 exact duplicates removed (mostly the 1-9 Dec 2010 overlap between the
   two source sheets), 2,566 zero-price sale lines removed, every remaining line classified as sale, return,
   stock write-off, non-merchandise or bad debt. Guest lines are kept for revenue but excluded from customer metrics.
   Full detail: `reports/data_quality_report.md`.
2. **SQL analysis** (`sql/`, SQLite): KPIs, trends with window functions (LAG, rolling averages, NTILE, RANK,
   cumulative sums), year-over-year on two comparable 12-month periods, Pareto/ABC, deciles, cohorts of new vs
   returning customers.
3. **Python EDA** (`scripts/eda.py`, notebook): charts, cross-checks of SQL against pandas.
4. **Excel workbook**: formula-driven KPI dashboard, 4 PivotTables with a slicer, Power Query summary.
5. **Power BI**: star schema, 24 DAX measures, 4 report pages; measures verified against SQL to the penny
   (`reports/powerbi_validation.md`).

## 3. Headline KPIs (1 Dec 2009 to 9 Dec 2011)

| KPI | Value |
|---|---|
| Gross sales | £19.64M |
| Returns | £0.72M (3.65% of gross; 2.43% excluding two bulk orders cancelled the same day) |
| Net sales | £18.93M |
| Orders | 39,516 |
| Average order value | £497 |
| Units sold | 11.19M |
| Registered customers who bought | 5,852 |
| Countries | 43 |

## 4. Findings

**F1. Growth is flat; the business is highly seasonal.** Net sales in Dec 2010 to Nov 2011 were £9.33M vs £9.16M a
year earlier (+1.9%). September to November alone deliver 37.5% of annual net sales, with November the peak month
in both years (£1.39M and £1.43M). The spring was weak in the second year (April -24% YoY) and the late summer and
September strong (September +20%).

**F2. The UK is 85% of revenue, but international customers buy in much larger baskets.** The UK generated £16.17M
(85.4%). The next markets are EIRE (£0.60M), the Netherlands (£0.55M), Germany (£0.37M) and France (£0.29M). AOV in
the Netherlands is £2,528 and in Australia £1,868, against £447 in the UK. EIRE's £0.60M comes from just 3 customer
accounts, a concentration risk.

**F3. Revenue is concentrated in a few customers.** The top 10% of registered customers (588 accounts) produce
63.3% of registered-customer net sales; the bottom 50% produce 6.4%. 72.4% of customers ordered more than once, so the
base is loyal, but losing a handful of top accounts would hurt.

**F4. Large orders drive revenue.** Orders above £1,000 are 8.6% of orders but 44.3% of sales, consistent with the
dataset note that many customers are wholesalers.

**F5. A fifth of the catalogue makes 80% of sales.** 1,037 products (22% of products with positive net sales) are
class A. The top items are the Regency Cakestand 3 Tier (£314k net), White Hanging Heart T-Light Holder (£252k) and
Jumbo Bag Red Retrospot (£181k). Half the catalogue (class C, 2,395 products) brings only 5% of sales.

**F6. Returns are low overall but concentrated.** Apart from two bulk orders reversed the same day, returns are 2.4%
of gross sales. Some products return far more often than average, e.g. White Cherry Lights (35.6%) and Fairy Cake
Flannel (26.0%) on more than £18k of sales each.

**F7. Stock write-offs are material.** 569k units were written off as damaged, missing or unsaleable. Valued at
average selling price (an upper-bound estimate, since cost is unknown) that is about £1.03M, with spikes in mid-2010.

**F8. Ordering is a weekday business.** Orders peak around noon on Tuesday to Thursday; there are almost no Saturday
orders (30 in two years). Guest checkouts account for 13.6% of net sales.

## 5. Recommendations

1. **Plan inventory and staffing for September to November.** Over a third of revenue lands in three months;
   pre-build stock of class A products by August and protect fulfilment capacity in November.
2. **Run a key-account programme.** Assign account management to the top 10% of customers (63% of revenue) and
   monitor their order recency monthly; the dashboard's customer page lists them.
3. **Grow international wholesale.** Netherlands, Australia and Switzerland show high AOV with few accounts; targeted
   B2B acquisition there adds revenue per order at lower fulfilment cost per pound.
4. **Rationalise the long tail.** Review the 2,395 class C products (5% of sales) for delisting or bundling, freeing
   working capital for class A lines.
5. **Investigate high-return products** (return rate above 15% on meaningful sales) for quality or description issues.
6. **Reduce write-offs.** Add reason codes to write-off entries (currently free text such as "damages", "?") and
   review the mid-2010 spikes with the warehouse.
7. **Convert guests to accounts.** 13.6% of sales cannot be tied to a customer; incentivise registration to enable
   retention analysis.

## 6. Limitations

- **No cost or margin data.** Profitability cannot be measured; "value leakage" (returns, write-offs) is used instead,
  and write-off value is an estimate at selling price.
- **Single retailer, 2009-2011.** Patterns are historical and specific to one UK online giftware business.
- **Guest checkouts** (22.6% of sale lines) have no customer ID, so customer metrics cover registered buyers only.
- **Country = customer's country**, not shipping destination or store location.
- **First month bias:** December 2009 is the first month in the data, so every customer active then counts as "new".
- **Dec 2011 is partial** (9 days) and is excluded from period comparisons.
- The two bulk orders (80,995 and 74,215 units) inflate the headline return rate; both raw and adjusted figures are shown.

## 7. Future improvements

RFM segmentation and cohort retention curves (planned in Project 2), demand forecasting for the Q4 peak,
basket analysis (market-basket association rules), and adding cost data if a source becomes available.
