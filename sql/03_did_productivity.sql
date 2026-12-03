-- 03_did_productivity.sql : Difference-in-differences on labour productivity.
-- Productivity = order lines picked per PAID labour hour (downtime included in the denominator).
-- Each treated group is compared with the control sites (S3, S4) over the same calendar window,
-- which nets out seasonality (Oct-Nov festive peak) and network-wide drift.
WITH g AS (
    SELECT site_group,
           SUM(CASE WHEN is_post = 0 THEN order_lines_picked END) * 1.0 /
           SUM(CASE WHEN is_post = 0 THEN paid_hours END)         AS lph_pre,
           SUM(CASE WHEN is_post = 1 THEN order_lines_picked END) * 1.0 /
           SUM(CASE WHEN is_post = 1 THEN paid_hours END)         AS lph_post
    FROM v_shift_kpis
    GROUP BY site_group
),
c AS (SELECT lph_pre AS c_pre, lph_post AS c_post FROM g WHERE site_group = 'control')
SELECT g.site_group,
       ROUND(g.lph_pre, 2)                                        AS lph_pre,
       ROUND(g.lph_post, 2)                                       AS lph_post,
       ROUND(g.lph_post - g.lph_pre, 2)                           AS delta_treated,
       ROUND(c.c_post - c.c_pre, 2)                               AS delta_control,
       ROUND((g.lph_post - g.lph_pre) - (c.c_post - c.c_pre), 2)  AS did_lines_per_hr,
       ROUND(((g.lph_post - g.lph_pre) - (c.c_post - c.c_pre)) / g.lph_pre, 4) AS did_pct_of_baseline
FROM g CROSS JOIN c
WHERE g.site_group <> 'control'
ORDER BY did_pct_of_baseline DESC;
