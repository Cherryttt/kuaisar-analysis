-- Exact additive split using endpoint averages of group share and penetration.
WITH selected AS (
    SELECT prior_date, current_date_key, delta FROM v_adjacent_search_changes
    ORDER BY ABS(delta) DESC, current_date_key LIMIT 1
), strata AS (
    SELECT d.event_date, COALESCE(f.search_active_level, '未知') AS search_active_level,
           COUNT(*) AS users, SUM(d.searched) AS search_users
    FROM v_user_days d LEFT JOIN user_features f USING (user_id)
    JOIN selected s ON d.event_date IN (s.prior_date, s.current_date_key)
    GROUP BY d.event_date, COALESCE(f.search_active_level, '未知')
), weighted AS (
    SELECT event_date, search_active_level,
           users / CAST(SUM(users) OVER (PARTITION BY event_date) AS DECIMAL(25,15)) AS weight,
           search_users / CAST(users AS DECIMAL(25,15)) AS penetration
    FROM strata
), endpoints AS (
    SELECT s.prior_date, s.current_date_key, s.delta, w.search_active_level,
           COALESCE(MAX(CASE WHEN w.event_date = s.prior_date THEN weight END), 0) AS w0,
           COALESCE(MAX(CASE WHEN w.event_date = s.current_date_key THEN weight END), 0) AS w1,
           MAX(CASE WHEN w.event_date = s.prior_date THEN penetration END) AS p0,
           MAX(CASE WHEN w.event_date = s.current_date_key THEN penetration END) AS p1
    FROM weighted w CROSS JOIN selected s
    GROUP BY s.prior_date, s.current_date_key, s.delta, w.search_active_level
), contributions AS (
    SELECT prior_date, current_date_key, delta, search_active_level, w0, w1, p0, p1,
           (w1-w0) * (COALESCE(p0,p1)+COALESCE(p1,p0))/2 AS mix_effect,
           (w0+w1) * (COALESCE(p1,p0)-COALESCE(p0,p1))/2 AS within_effect
    FROM endpoints
)
SELECT *, mix_effect + within_effect AS total_contribution
FROM contributions ORDER BY ABS(mix_effect + within_effect) DESC, search_active_level;
