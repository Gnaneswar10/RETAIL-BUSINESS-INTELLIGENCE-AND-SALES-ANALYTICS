-- Q7. Which products lose the most value to returns? (min. GBP 5,000 gross sales to avoid noise)
SELECT stock_code, product_name,
       ROUND(SUM(gross_sales), 2) AS gross_sales,
       ROUND(SUM(returns_value), 2) AS returns_value,
       ROUND(100.0 * SUM(returns_value) / SUM(gross_sales), 1) AS return_rate_pct,
       MAX(CASE WHEN is_bulk_outlier = 1 THEN 1 ELSE 0 END) AS has_bulk_outlier
FROM merch
GROUP BY stock_code, product_name
HAVING SUM(gross_sales) >= 5000
ORDER BY returns_value DESC
LIMIT 20;
