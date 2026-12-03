-- 01_view_shift_kpis.sql : one row per worker-shift with downtime pivoted and period flags.
DROP VIEW IF EXISTS v_shift_kpis;
CREATE VIEW v_shift_kpis AS
WITH dt AS (
    SELECT shift_id,
           SUM(minutes)                                                   AS downtime_min,
           SUM(CASE WHEN category = 'fatigue_recovery' THEN minutes ELSE 0 END) AS dt_fatigue,
           SUM(CASE WHEN category = 'injury_first_aid' THEN minutes ELSE 0 END) AS dt_injury,
           SUM(CASE WHEN category = 'equipment'        THEN minutes ELSE 0 END) AS dt_equipment,
           SUM(CASE WHEN category = 'congestion'       THEN minutes ELSE 0 END) AS dt_congestion,
           SUM(CASE WHEN category = 'planned_break'    THEN minutes ELSE 0 END) AS dt_planned_break
    FROM downtime_events
    GROUP BY shift_id
)
SELECT s.*,
       si."group"                                             AS site_group,
       CASE WHEN s.shift_date >= '2025-07-01' THEN 1 ELSE 0 END AS is_post,
       strftime('%Y-%m', s.shift_date)                        AS month,
       COALESCE(dt.downtime_min, 0)     AS downtime_min,
       COALESCE(dt.dt_fatigue, 0)       AS dt_fatigue,
       COALESCE(dt.dt_injury, 0)        AS dt_injury,
       COALESCE(dt.dt_equipment, 0)     AS dt_equipment,
       COALESCE(dt.dt_congestion, 0)    AS dt_congestion,
       COALESCE(dt.dt_planned_break, 0) AS dt_planned_break,
       s.order_lines_picked - s.pick_errors AS good_lines,
       w.hourly_wage_inr
FROM shifts s
JOIN sites   si ON si.site_id = s.site_id
JOIN workers w  ON w.worker_id = s.worker_id
LEFT JOIN dt    ON dt.shift_id = s.shift_id;
