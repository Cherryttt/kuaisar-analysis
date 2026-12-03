-- Whole-row duplicates were removed before import, preserving genuine repeated actions.
CREATE OR REPLACE VIEW v_rec_clean AS
SELECT event_id, user_id, item_id, event_time, event_date, playing_time, duration_ms,
       click, like_flag, search_flag, search_item_related,
       CASE WHEN playing_time >= 0 THEN 1 ELSE 0 END AS valid_play,
       CASE WHEN playing_time >= 0 AND duration_ms > 0 THEN 1 ELSE 0 END AS valid_duration,
       CASE WHEN playing_time >= 0 AND duration_ms > 0 AND playing_time >= duration_ms
            THEN 1 ELSE 0 END AS complete_proxy
FROM rec_events;

CREATE OR REPLACE VIEW v_search_sessions AS
SELECT user_id, session_id, MIN(event_date) AS event_date,
       MIN(session_time) AS session_time, MIN(search_source) AS search_source,
       COUNT(*) AS result_rows, MAX(CASE WHEN click_cnt > 0 THEN 1 ELSE 0 END) AS session_clicked
FROM search_results
GROUP BY user_id, session_id;

CREATE OR REPLACE VIEW v_user_days AS
SELECT event_date, user_id, MAX(searched) AS searched, MAX(recommended) AS recommended
FROM (
    SELECT event_date, user_id, 0 AS searched, 1 AS recommended FROM rec_events
    UNION ALL
    SELECT event_date, user_id, 1, 0 FROM v_search_sessions
) AS activity
GROUP BY event_date, user_id;
