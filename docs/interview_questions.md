# Interview Prep: Retail BI and Sales Analytics

**1. Walk me through the project.**
I took 1.07M real transactions from a UK online giftware retailer (UCI Online Retail II), built a reproducible Python
cleaning pipeline, answered 13 business questions in SQL, and delivered the results as an Excel workbook and a Power
BI star-schema model. Key outcome: revenue is flat and very seasonal (37.5% in Sep-Nov), the top 10% of customers
drive 63% of sales, and 22% of products make 80% of revenue.

**2. What data quality problems did you find?**
34k exact duplicates (the two source sheets overlap for 1-9 Dec 2010), 243k lines without a customer ID, cancellations
mixed with sales, zero-price write-off lines with free-text reasons, and non-product codes like postage and bank fees.
I classified every line instead of deleting, so finance totals and product metrics can both be computed correctly.

**3. How did you treat cancellations and outliers?**
Cancellations (invoice prefix C) are returns, subtracted to get net sales. Two bulk orders of 81k and 74k units were
cancelled the same day; I flagged rather than deleted them so net revenue stays right, and reported the return rate
both with (3.65%) and without (2.4%) them.

**4. Which SQL techniques did you use?**
CTEs, LAG for month-over-month growth, rolling averages with window frames, running sums for Pareto/ABC, NTILE for
customer deciles, RANK for markets, and conditional aggregation for year-over-year on comparable periods.

**5. Why compare Dec-Nov periods instead of calendar years?**
The data starts 1 Dec 2009 and ends 9 Dec 2011, so calendar years are incomplete. Two Dec-Nov windows give two full,
comparable 12-month periods.

**6. How did you check your numbers?**
SQL KPIs are recomputed in pandas in tests, breakdowns must sum to totals, the Excel dashboard is checked against SQL,
and I deployed the Power BI model to the Power BI engine and reconciled every key DAX measure with SQL to the penny.

**7. Why can't you report profit?**
The dataset has no cost data. Instead of inventing margins, I analysed value leakage: returns and stock write-offs.
Write-off value is clearly labelled as an estimate at selling price.

**8. What would you recommend to management?**
Prepare stock and capacity for Sep-Nov, run a key-account programme for the top 10% of customers, target
high-basket international wholesale markets (Netherlands, Australia), review the long tail of class C products, and
fix the products with high return rates.

**9. Why a star schema in Power BI?**
One fact table at invoice-line grain with date, product, customer and geography dimensions keeps DAX simple, makes
filters behave predictably, and lets time-intelligence functions work off a proper date table.

**10. What would you do next?**
RFM segmentation and cohort retention, forecasting the Q4 peak, and market-basket analysis to drive bundles.
