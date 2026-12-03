-- 07_cost_per_order.sql : fully-loaded labour + injury cost per order line, by group and period.
-- Overtime is paid at 2x the ordinary rate (Factories Act, 1948, s.59), i.e. a 1x premium on top of base.
WITH lab AS (
    SELECT site_group, is_post,
           SUM(paid_hours * hourly_wage_inr + overtime_hours * hourly_wage_inr) AS labour_cost_inr,
           SUM(order_lines_picked)                                             AS lines,
           SUM(good_lines)                                                     AS good_lines
    FROM v_shift_kpis GROUP BY site_group, is_post
),
inj AS (
    SELECT si."group" AS site_group,
           CASE WHEN i.incident_date >= '2025-07-01' THEN 1 ELSE 0 END AS is_post,
           SUM(direct_cost_inr) AS injury_cost_inr
    FROM incidents i JOIN sites si ON si.site_id = i.site_id GROUP BY 1, 2
)
SELECT l.site_group,
       CASE l.is_post WHEN 0 THEN 'pre' ELSE 'post' END                     AS period,
       ROUND(l.labour_cost_inr, 0)                                          AS labour_cost_inr,
       ROUND(COALESCE(j.injury_cost_inr, 0), 0)                             AS injury_cost_inr,
       l.lines, l.good_lines,
       ROUND(l.labour_cost_inr / l.good_lines, 3)                           AS labour_cost_per_good_line,
       ROUND((l.labour_cost_inr + COALESCE(j.injury_cost_inr, 0)) / l.good_lines, 3) AS total_cost_per_good_line
FROM lab l LEFT JOIN inj j ON j.site_group = l.site_group AND j.is_post = l.is_post
ORDER BY l.site_group, l.is_post;
