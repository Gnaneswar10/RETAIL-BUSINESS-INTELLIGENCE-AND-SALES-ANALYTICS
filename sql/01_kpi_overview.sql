-- Q1. What are the headline KPIs for the full period?
SELECT ROUND(SUM(gross_sales), 2)                                   AS gross_sales,
       ROUND(SUM(returns_value), 2)                                 AS returns_value,
       ROUND(SUM(gross_sales) - SUM(returns_value), 2)              AS net_sales,
       ROUND(100.0 * SUM(returns_value) / SUM(gross_sales), 2)      AS return_rate_pct,
       (SELECT COUNT(*) FROM orders)                                AS orders,
       ROUND((SELECT AVG(order_value) FROM orders), 2)              AS avg_order_value,
       SUM(CASE WHEN line_type = 'sale' THEN quantity END)          AS units_sold,
       COUNT(DISTINCT CASE WHEN customer_id <> '' AND line_type = 'sale' THEN customer_id END) AS registered_customers,
       COUNT(DISTINCT country)                                      AS countries,
       COUNT(DISTINCT stock_code)                                   AS products
FROM merch;
