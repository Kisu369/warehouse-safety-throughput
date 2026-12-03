-- 06_safety_outcomes.sql : safety KPIs per group and period.
-- TRIR  = (recordable + lost-time incidents) x 200,000 / hours worked   (OSHA convention)
-- LTIFR = lost-time incidents x 1,000,000 / hours worked
WITH hrs AS (
    SELECT site_group, is_post, SUM(paid_hours) AS hours FROM v_shift_kpis GROUP BY site_group, is_post
),
inc AS (
    SELECT si."group" AS site_group,
           CASE WHEN i.incident_date >= '2025-07-01' THEN 1 ELSE 0 END AS is_post,
           COUNT(*)                                                     AS all_incidents,
           SUM(CASE WHEN severity IN ('recordable','lost_time') THEN 1 ELSE 0 END) AS recordables,
           SUM(CASE WHEN severity = 'lost_time' THEN 1 ELSE 0 END)      AS lost_time_cases,
           SUM(lost_days)                                               AS lost_days,
           SUM(direct_cost_inr)                                         AS direct_cost_inr
    FROM incidents i JOIN sites si ON si.site_id = i.site_id
    GROUP BY 1, 2
)
SELECT h.site_group,
       CASE h.is_post WHEN 0 THEN 'pre' ELSE 'post' END       AS period,
       ROUND(h.hours, 0)                                      AS hours_worked,
       COALESCE(i.all_incidents, 0)                           AS all_incidents,
       COALESCE(i.recordables, 0)                             AS recordables,
       COALESCE(i.lost_time_cases, 0)                         AS lost_time_cases,
       COALESCE(i.lost_days, 0)                               AS lost_days,
       ROUND(COALESCE(i.recordables, 0) * 200000.0 / h.hours, 2)     AS trir,
       ROUND(COALESCE(i.lost_time_cases, 0) * 1000000.0 / h.hours, 2) AS ltifr,
       ROUND(COALESCE(i.direct_cost_inr, 0), 0)               AS injury_cost_inr
FROM hrs h LEFT JOIN inc i ON i.site_group = h.site_group AND i.is_post = h.is_post
ORDER BY h.site_group, h.is_post;
