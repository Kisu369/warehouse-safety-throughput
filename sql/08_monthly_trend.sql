-- 08_monthly_trend.sql : monthly KPI series per group (feeds the Excel model and charts).
SELECT month,
       site_group,
       SUM(order_lines_picked)                                          AS lines,
       SUM(good_lines)                                                  AS good_lines,
       ROUND(SUM(paid_hours), 1)                                        AS paid_hours,
       ROUND(SUM(overtime_hours), 1)                                    AS overtime_hours,
       ROUND(SUM(downtime_min) / 60.0, 1)                               AS downtime_hours,
       ROUND(SUM(avg_cycle_sec * order_lines_picked) / SUM(order_lines_picked), 2) AS wtd_cycle_sec,
       ROUND(SUM(paid_hours * hourly_wage_inr + overtime_hours * hourly_wage_inr), 0) AS labour_cost_inr
FROM v_shift_kpis
GROUP BY month, site_group
ORDER BY month, site_group;
