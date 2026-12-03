SELECT event_date, COUNT(*) AS rec_events,
       SUM(CASE WHEN search_flag = 1 THEN 1 ELSE 0 END) AS rec_search_events,
       SUM(CASE WHEN search_flag = 1 AND search_item_related = 1 THEN 1 ELSE 0 END) AS related_search_events,
       COUNT(DISTINCT CASE WHEN search_flag = 1 THEN user_id END) AS users_with_rec_search_flag
FROM v_rec_clean GROUP BY event_date ORDER BY event_date;
