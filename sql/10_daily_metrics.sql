WITH users AS (
    SELECT event_date, COUNT(*) AS active_users, SUM(searched) AS search_users,
           SUM(recommended) AS rec_users
    FROM v_user_days GROUP BY event_date
), sessions AS (
    SELECT event_date, COUNT(*) AS search_sessions, SUM(session_clicked) AS clicked_sessions
    FROM v_search_sessions GROUP BY event_date
), recommendation AS (
    SELECT event_date, COUNT(*) AS rec_events, SUM(CASE WHEN like_flag = 1 THEN 1 ELSE 0 END) AS rec_likes,
           SUM(CASE WHEN valid_play = 1 THEN 1 ELSE 0 END) AS valid_play_events,
           SUM(CASE WHEN valid_duration = 1 THEN 1 ELSE 0 END) AS valid_duration_events,
           AVG(CASE WHEN valid_play = 1 THEN playing_time END) AS avg_play_ms,
           SUM(CASE WHEN valid_duration = 1 AND complete_proxy = 1 THEN 1 ELSE 0 END) AS completed_events,
           SUM(CASE WHEN search_flag = 1 THEN 1 ELSE 0 END) AS rec_search_events
    FROM v_rec_clean GROUP BY event_date
)
SELECT u.event_date, active_users, search_users, rec_users,
       search_users / active_users AS search_penetration,
       COALESCE(search_sessions, 0) AS search_sessions,
       COALESCE(clicked_sessions, 0) AS clicked_sessions,
       clicked_sessions / NULLIF(search_sessions, 0) AS search_session_click_rate,
       COALESCE(rec_events, 0) AS rec_events, COALESCE(rec_likes, 0) AS rec_likes,
       rec_likes / NULLIF(rec_events, 0) AS rec_like_rate,
       COALESCE(valid_play_events, 0) AS valid_play_events,
       COALESCE(valid_duration_events, 0) AS valid_duration_events,
       avg_play_ms, COALESCE(completed_events, 0) AS completed_events,
       completed_events / NULLIF(valid_duration_events, 0) AS completion_proxy_rate,
       COALESCE(rec_search_events, 0) AS rec_search_events,
       rec_search_events / NULLIF(rec_events, 0) AS rec_search_flag_rate
FROM users u
LEFT JOIN sessions s USING (event_date)
LEFT JOIN recommendation r USING (event_date)
ORDER BY u.event_date;
