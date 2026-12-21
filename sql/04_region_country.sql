-- Q4. Which countries and regions drive revenue, and how does order value differ?
WITH c AS (
    SELECT region, country, SUM(gross_sales) - SUM(returns_value) AS net_sales,
           COUNT(DISTINCT CASE WHEN line_type = 'sale' THEN invoice END) AS orders,
           COUNT(DISTINCT CASE WHEN customer_id <> '' THEN customer_id END) AS customers,
           SUM(returns_value) / NULLIF(SUM(gross_sales), 0) AS return_rate
    FROM merch GROUP BY region, country
)
SELECT RANK() OVER (ORDER BY net_sales DESC) AS revenue_rank, region, country,
       ROUND(net_sales, 2) AS net_sales,
       ROUND(100.0 * net_sales / SUM(net_sales) OVER (), 2) AS share_pct,
       orders, customers, ROUND(net_sales / NULLIF(orders, 0), 2) AS avg_order_value,
       ROUND(100.0 * return_rate, 2) AS return_rate_pct
FROM c ORDER BY net_sales DESC;
