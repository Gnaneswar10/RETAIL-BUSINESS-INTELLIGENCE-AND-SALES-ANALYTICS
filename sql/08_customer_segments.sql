-- Q8. How concentrated is revenue among registered customers? Decile analysis with NTILE.
WITH c AS (
    SELECT customer_id, SUM(gross_sales) - SUM(returns_value) AS net_sales,
           COUNT(DISTINCT CASE WHEN line_type = 'sale' THEN invoice END) AS orders
    FROM merch WHERE customer_id <> '' GROUP BY customer_id
), d AS (
    SELECT *, NTILE(10) OVER (ORDER BY net_sales DESC) AS decile FROM c
)
SELECT decile, COUNT(*) AS customers, ROUND(SUM(net_sales), 2) AS net_sales,
       ROUND(100.0 * SUM(net_sales) / SUM(SUM(net_sales)) OVER (), 1) AS share_pct,
       ROUND(100.0 * SUM(SUM(net_sales)) OVER (ORDER BY decile) / SUM(SUM(net_sales)) OVER (), 1) AS cum_share_pct,
       ROUND(AVG(orders), 1) AS avg_orders,
       ROUND(100.0 * SUM(CASE WHEN orders = 1 THEN 1 ELSE 0 END) / COUNT(*), 1) AS one_time_buyers_pct
FROM d GROUP BY decile ORDER BY decile;
