-- Q9. Each month, how much revenue comes from new vs returning registered customers?
WITH first_order AS (
    SELECT customer_id, MIN(order_month) AS first_month FROM orders WHERE customer_id <> '' GROUP BY customer_id
)
SELECT o.order_month,
       COUNT(DISTINCT CASE WHEN o.order_month = f.first_month THEN o.customer_id END) AS new_customers,
       COUNT(DISTINCT CASE WHEN o.order_month > f.first_month THEN o.customer_id END) AS returning_customers,
       ROUND(SUM(CASE WHEN o.order_month = f.first_month THEN o.order_value ELSE 0 END), 2) AS new_customer_sales,
       ROUND(SUM(CASE WHEN o.order_month > f.first_month THEN o.order_value ELSE 0 END), 2) AS returning_customer_sales
FROM orders o JOIN first_order f USING (customer_id)
GROUP BY o.order_month ORDER BY o.order_month;
