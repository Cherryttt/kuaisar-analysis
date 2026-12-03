-- A cohort and its next day must both be complete.
SELECT d.event_date, COUNT(*) AS cohort_users, COUNT(n.user_id) AS next_day_users,
       COUNT(n.user_id) / COUNT(*) AS next_day_return_rate
FROM v_user_days d
LEFT JOIN v_user_days n
    ON n.user_id = d.user_id AND n.event_date = DATE_ADD(d.event_date, INTERVAL 1 DAY)
WHERE d.event_date BETWEEN '2023-05-23' AND '2023-05-29'
GROUP BY d.event_date ORDER BY d.event_date;
