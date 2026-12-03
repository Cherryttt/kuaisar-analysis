CREATE OR REPLACE VIEW v_adjacent_search_changes AS
WITH daily AS (
    SELECT event_date, SUM(searched) / CAST(COUNT(*) AS DECIMAL(25,15)) AS penetration
    FROM v_user_days WHERE event_date BETWEEN '2023-05-23' AND '2023-05-30'
    GROUP BY event_date
), paired AS (
    SELECT event_date AS current_date_key, penetration,
           LAG(event_date) OVER (ORDER BY event_date) AS prior_date,
           LAG(penetration) OVER (ORDER BY event_date) AS prior_penetration
    FROM daily
)
SELECT prior_date, current_date_key, prior_penetration, penetration,
       penetration - prior_penetration AS delta
FROM paired WHERE DATEDIFF(current_date_key, prior_date) = 1;

SELECT prior_date, current_date_key, prior_penetration, penetration, delta
FROM v_adjacent_search_changes ORDER BY ABS(delta) DESC, current_date_key;
