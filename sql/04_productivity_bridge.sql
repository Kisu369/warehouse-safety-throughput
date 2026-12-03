-- 04_productivity_bridge.sql : Why did productivity move? Split the DiD into two levers.
--   lines/paid hr = (productive minutes / paid minutes) x (3600 / cycle seconds)
--                 =      availability                 x      pick speed
-- ln(LPH) = ln(availability) + ln(speed), so DiD in logs splits additively.
-- Positive "speed" = faster picking; negative = the cycle-time penalty of the intervention.
WITH g AS (
    SELECT site_group, is_post,
           1.0 - SUM(downtime_min) * 1.0 / SUM(paid_hours * 60)             AS availability,
           SUM(order_lines_picked) * 1.0 /
               SUM(paid_hours * 60 - downtime_min) * 60.0                   AS lines_per_productive_hr,
           SUM(avg_cycle_sec * order_lines_picked) / SUM(order_lines_picked) AS wtd_cycle_sec
    FROM v_shift_kpis
    GROUP BY site_group, is_post
),
d AS (
    SELECT site_group,
           LN(MAX(CASE WHEN is_post=1 THEN availability END) / MAX(CASE WHEN is_post=0 THEN availability END))  AS ln_avail,
           LN(MAX(CASE WHEN is_post=1 THEN lines_per_productive_hr END) /
              MAX(CASE WHEN is_post=0 THEN lines_per_productive_hr END))                                         AS ln_speed,
           MAX(CASE WHEN is_post=0 THEN availability END)  AS avail_pre,
           MAX(CASE WHEN is_post=1 THEN availability END)  AS avail_post,
           MAX(CASE WHEN is_post=0 THEN wtd_cycle_sec END) AS cycle_pre,
           MAX(CASE WHEN is_post=1 THEN wtd_cycle_sec END) AS cycle_post
    FROM g GROUP BY site_group
)
SELECT d.site_group,
       ROUND(d.avail_pre, 4)  AS availability_pre,
       ROUND(d.avail_post, 4) AS availability_post,
       ROUND(d.cycle_pre, 2)  AS cycle_sec_pre,
       ROUND(d.cycle_post, 2) AS cycle_sec_post,
       ROUND(d.ln_avail - c.ln_avail, 4)                              AS did_log_availability,
       ROUND(d.ln_speed - c.ln_speed, 4)                              AS did_log_speed,
       ROUND((d.ln_avail - c.ln_avail) + (d.ln_speed - c.ln_speed), 4) AS did_log_total,
       ROUND(EXP((d.ln_avail - c.ln_avail) + (d.ln_speed - c.ln_speed)) - 1, 4) AS net_productivity_change
FROM d CROSS JOIN (SELECT ln_avail, ln_speed FROM d WHERE site_group = 'control') c
WHERE d.site_group <> 'control'
ORDER BY net_productivity_change DESC;
