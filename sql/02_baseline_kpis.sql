-- 02_baseline_kpis.sql : pre-period (Jan-Jun 2025) KPI baseline per site.
-- Shows the sites were comparable before any intervention went live.
SELECT site_id,
       site_group,
       COUNT(*)                                              AS worker_shifts,
       ROUND(SUM(order_lines_picked) * 1.0 / SUM(paid_hours), 2) AS lines_per_paid_hr,
       ROUND(AVG(avg_cycle_sec), 2)                          AS avg_cycle_sec,
       ROUND(AVG(downtime_min), 1)                           AS avg_downtime_min,
       ROUND(AVG(downtime_min) / AVG(paid_hours * 60), 4)    AS downtime_share,
       ROUND(SUM(pick_errors) * 1.0 / SUM(order_lines_picked), 4) AS error_rate
FROM v_shift_kpis
WHERE is_post = 0
GROUP BY site_id, site_group
ORDER BY site_id;
