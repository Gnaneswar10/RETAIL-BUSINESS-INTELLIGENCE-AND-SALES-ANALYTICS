-- Q6. ABC (Pareto) classification: A = products making the first 80% of net sales, B = next 15%, C = rest.
WITH p AS (
    SELECT stock_code, SUM(gross_sales) - SUM(returns_value) AS net_sales
    FROM merch GROUP BY stock_code HAVING net_sales > 0
), r AS (
    SELECT stock_code, net_sales,
           SUM(net_sales) OVER (ORDER BY net_sales DESC ROWS UNBOUNDED PRECEDING) / SUM(net_sales) OVER () AS cum_share
    FROM p
), c AS (
    SELECT *, CASE WHEN cum_share <= 0.80 THEN 'A' WHEN cum_share <= 0.95 THEN 'B' ELSE 'C' END AS abc_class FROM r
)
SELECT abc_class, COUNT(*) AS products,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS share_of_products_pct,
       ROUND(SUM(net_sales), 2) AS net_sales,
       ROUND(100.0 * SUM(net_sales) / SUM(SUM(net_sales)) OVER (), 1) AS share_of_sales_pct
FROM c GROUP BY abc_class ORDER BY abc_class;
