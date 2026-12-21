-- Q11. Inventory signal: stock written off (damaged, missing, etc.) by month.
-- Write-off lines carry no price, so value is ESTIMATED at each product's average sale price.
WITH price AS (
    SELECT stock_code, SUM(line_revenue) / SUM(quantity) AS avg_price FROM sales WHERE line_type = 'sale' GROUP BY stock_code
)
SELECT s.invoice_month, COUNT(*) AS writeoff_lines, -SUM(s.quantity) AS units_written_off,
       ROUND(-SUM(s.quantity * COALESCE(p.avg_price, 0)), 2) AS est_value_at_avg_sale_price
FROM sales s LEFT JOIN price p USING (stock_code)
WHERE s.line_type = 'stock_adjustment' AND ABS(s.quantity) < 10000
GROUP BY s.invoice_month ORDER BY s.invoice_month;
