WITH per_user AS (
    SELECT user_id, MAX(searched) AS searched, MAX(recommended) AS recommended
    FROM v_user_days GROUP BY user_id
)
SELECT CASE WHEN searched = 1 AND recommended = 1 THEN '混合使用'
            WHEN searched = 1 THEN '仅搜索' ELSE '仅推荐' END AS user_segment,
       COALESCE(f.search_active_level, '未知') AS search_active_level, COUNT(*) AS users
FROM per_user u LEFT JOIN user_features f USING (user_id)
GROUP BY user_segment, COALESCE(f.search_active_level, '未知')
ORDER BY user_segment, search_active_level;
