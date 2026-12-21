-- Q2. How do net sales trend month to month? (LAG for MoM growth, 3-month rolling average)
-- Dec 2011 holds only 9 days of data and is flagged as partial.
WITH m AS (
    SELECT invoice_month, SUM(gross_sales) - SUM(returns_value) AS net_sales,
           COUNT(DISTINCT CASE WHEN line_type = 'sale' THEN invoice END) AS orders
    FROM merch GROUP BY invoice_month
)
SELECT invoice_month, ROUND(net_sales, 2) AS net_sales, orders,
       ROUND(100.0 * (net_sales - LAG(net_sales) OVER w) / LAG(net_sales) OVER w, 1) AS mom_growth_pct,
       ROUND(AVG(net_sales) OVER (ORDER BY invoice_month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS rolling_3m_avg,
       CASE WHEN invoice_month = '2011-12-01' THEN 1 ELSE 0 END AS is_partial_month
FROM m WINDOW w AS (ORDER BY invoice_month)
ORDER BY invoice_month;
