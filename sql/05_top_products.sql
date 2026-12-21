-- Q5. Top 25 products by net sales, with units, average price, customer reach and return rate.
SELECT stock_code, product_name,
       ROUND(SUM(gross_sales) - SUM(returns_value), 2) AS net_sales,
       SUM(CASE WHEN line_type = 'sale' THEN quantity END) AS units_sold,
       ROUND(SUM(gross_sales) / SUM(CASE WHEN line_type = 'sale' THEN quantity END), 2) AS avg_unit_price,
       COUNT(DISTINCT CASE WHEN customer_id <> '' THEN customer_id END) AS customers,
       ROUND(100.0 * SUM(returns_value) / SUM(gross_sales), 2) AS return_rate_pct
FROM merch
GROUP BY stock_code, product_name
ORDER BY net_sales DESC
LIMIT 25;
