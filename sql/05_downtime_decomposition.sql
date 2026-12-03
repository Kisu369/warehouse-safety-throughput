-- 05_downtime_decomposition.sql : minutes of downtime per worker-shift by category, pre vs post,
-- with the control-adjusted (DiD) change. Shows WHERE the recovered time comes from.
WITH long AS (
    SELECT site_group, is_post, 'fatigue_recovery' AS category, dt_fatigue AS m FROM v_shift_kpis
    UNION ALL SELECT site_group, is_post, 'injury_first_aid', dt_injury        FROM v_shift_kpis
    UNION ALL SELECT site_group, is_post, 'equipment',        dt_equipment     FROM v_shift_kpis
    UNION ALL SELECT site_group, is_post, 'congestion',       dt_congestion    FROM v_shift_kpis
    UNION ALL SELECT site_group, is_post, 'planned_break',    dt_planned_break FROM v_shift_kpis
),
a AS (
    SELECT site_group, category,
           AVG(CASE WHEN is_post = 0 THEN m END) AS pre_min,
           AVG(CASE WHEN is_post = 1 THEN m END) AS post_min
    FROM long GROUP BY site_group, category
)
SELECT a.site_group, a.category,
       ROUND(a.pre_min, 1)  AS pre_min_per_shift,
       ROUND(a.post_min, 1) AS post_min_per_shift,
       ROUND((a.post_min - a.pre_min) - (c.post_min - c.pre_min), 1) AS did_min_per_shift
FROM a JOIN a c ON c.category = a.category AND c.site_group = 'control'
WHERE a.site_group <> 'control'
ORDER BY a.site_group, did_min_per_shift;
