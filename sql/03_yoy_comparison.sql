-- Q3. Year-over-year: two complete 12-month periods (Dec-Nov) compared month by month.
WITH p AS (
    SELECT CASE WHEN invoice_month BETWEEN '2009-12-01' AND '2010-11-01' THEN 'P1_Dec09_Nov10'
                WHEN invoice_month BETWEEN '2010-12-01' AND '2011-11-01' THEN 'P2_Dec10_Nov11' END AS period,
           CAST(strftime('%m', invoice_month) AS INTEGER) AS month_no,
           gross_sales - returns_value AS net, line_type, invoice, customer_id
    FROM merch
)
SELECT month_no,
       ROUND(SUM(CASE WHEN period = 'P1_Dec09_Nov10' THEN net END), 2) AS p1_net_sales,
       ROUND(SUM(CASE WHEN period = 'P2_Dec10_Nov11' THEN net END), 2) AS p2_net_sales,
       ROUND(100.0 * (SUM(CASE WHEN period = 'P2_Dec10_Nov11' THEN net END)
                    - SUM(CASE WHEN period = 'P1_Dec09_Nov10' THEN net END))
             / SUM(CASE WHEN period = 'P1_Dec09_Nov10' THEN net END), 1) AS yoy_growth_pct
FROM p WHERE period IS NOT NULL
GROUP BY month_no
ORDER BY CASE WHEN month_no = 12 THEN 0 ELSE month_no END;
