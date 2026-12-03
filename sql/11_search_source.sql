SELECT event_date, COALESCE(search_source, '未知') AS search_source,
       COUNT(*) AS search_sessions, SUM(session_clicked) AS clicked_sessions,
       AVG(session_clicked) AS search_session_click_rate
FROM v_search_sessions GROUP BY event_date, COALESCE(search_source, '未知')
ORDER BY event_date, search_source;
