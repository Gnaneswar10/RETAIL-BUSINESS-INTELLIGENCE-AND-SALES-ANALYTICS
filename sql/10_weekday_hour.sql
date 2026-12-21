-- Q10. When do orders happen? Orders and sales by weekday and hour (0 = Sunday).
SELECT CAST(strftime('%w', order_ts) AS INTEGER) AS weekday_no,
       CASE strftime('%w', order_ts) WHEN '0' THEN 'Sun' WHEN '1' THEN 'Mon' WHEN '2' THEN 'Tue' WHEN '3' THEN 'Wed'
            WHEN '4' THEN 'Thu' WHEN '5' THEN 'Fri' ELSE 'Sat' END AS weekday,
       CAST(strftime('%H', order_ts) AS INTEGER) AS hour,
       COUNT(*) AS orders, ROUND(SUM(order_value), 2) AS sales
FROM orders GROUP BY weekday_no, hour ORDER BY weekday_no, hour;
