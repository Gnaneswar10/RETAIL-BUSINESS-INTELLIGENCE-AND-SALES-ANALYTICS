-- Reusable views over the cleaned transaction table `sales` (loaded by scripts/run_sql.py).
-- merch = merchandise lines only (sales + returns); non-product, write-off and bad-debt lines excluded.
DROP VIEW IF EXISTS merch;
CREATE VIEW merch AS
SELECT *, CASE WHEN line_type = 'sale' THEN line_revenue ELSE 0 END AS gross_sales,
          CASE WHEN line_type = 'return' THEN -line_revenue ELSE 0 END AS returns_value
FROM sales
WHERE line_type IN ('sale', 'return');

-- One row per sales invoice (order).
DROP VIEW IF EXISTS orders;
CREATE VIEW orders AS
SELECT invoice, MIN(invoice_ts) AS order_ts, MIN(invoice_month) AS order_month, customer_id, country, region,
       SUM(line_revenue) AS order_value, SUM(quantity) AS units, COUNT(*) AS lines
FROM sales
WHERE line_type = 'sale'
GROUP BY invoice, customer_id, country, region;
