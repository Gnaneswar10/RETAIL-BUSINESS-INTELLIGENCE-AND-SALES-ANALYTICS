-- Q13. Order size mix: are sales driven by small baskets or wholesale-size orders?
SELECT CASE WHEN order_value < 100 THEN '1: < 100' WHEN order_value < 250 THEN '2: 100-250'
            WHEN order_value < 500 THEN '3: 250-500' WHEN order_value < 1000 THEN '4: 500-1k' ELSE '5: 1k+' END AS order_band,
       COUNT(*) AS orders, ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS share_of_orders_pct,
       ROUND(SUM(order_value), 2) AS sales, ROUND(100.0 * SUM(order_value) / SUM(SUM(order_value)) OVER (), 1) AS share_of_sales_pct
FROM orders GROUP BY order_band ORDER BY order_band;
