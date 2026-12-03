WITH items AS (
    SELECT COALESCE(i.first_level_category_name, '未知') AS category, r.like_flag,
           r.valid_play, r.playing_time
    FROM v_rec_clean r LEFT JOIN item_features i USING (item_id)
)
SELECT category, COUNT(*) AS rec_events,
       AVG(CASE WHEN like_flag = 1 THEN 1 ELSE 0 END) AS rec_like_rate,
       AVG(CASE WHEN valid_play = 1 THEN playing_time END) AS avg_play_ms
FROM items GROUP BY category ORDER BY rec_events DESC, category;
