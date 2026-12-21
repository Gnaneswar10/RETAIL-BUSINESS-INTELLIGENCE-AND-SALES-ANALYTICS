-- Q12. Which price bands generate revenue? (unit price in GBP)
SELECT CASE WHEN unit_price < 1 THEN '1: < 1' WHEN unit_price < 2 THEN '2: 1-2' WHEN unit_price < 5 THEN '3: 2-5'
            WHEN unit_price < 10 THEN '4: 5-10' ELSE '5: 10+' END AS price_band,
       COUNT(DISTINCT stock_code) AS products, SUM(quantity) AS units,
       ROUND(SUM(line_revenue), 2) AS gross_sales,
       ROUND(100.0 * SUM(line_revenue) / SUM(SUM(line_revenue)) OVER (), 1) AS share_pct
FROM sales WHERE line_type = 'sale'
GROUP BY price_band ORDER BY price_band;
