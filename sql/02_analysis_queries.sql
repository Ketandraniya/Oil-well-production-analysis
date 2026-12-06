-- =====================================================================
-- 02_analysis_queries.sql   (PostgreSQL)
-- SQL analysis on the cleaned tables. Run AFTER the Python scripts,
-- connected to the "volve" database.
-- Each query answers one business question - good material for interviews.
--
-- PostgreSQL notes:
--   * ROUND(x, 2) only works on NUMERIC, so values are cast with ::numeric
--   * EXTRACT(YEAR FROM date) instead of MySQL's YEAR(date)
--   * date - date gives a number of days
-- =====================================================================

-- Q1. How much did each well produce over its life, and what share of the field?
SELECT  well,
        ROUND((SUM(oil_sm3) / 1e6)::numeric, 3)                            AS cum_oil_million_sm3,
        ROUND((SUM(oil_sm3) * 100 / SUM(SUM(oil_sm3)) OVER ())::numeric, 1) AS share_pct,
        ROUND((SUM(gas_sm3) / 1e6)::numeric, 1)                            AS cum_gas_million_sm3,
        ROUND((SUM(water_sm3) / 1e6)::numeric, 3)                          AS cum_water_million_sm3
FROM    well_daily
WHERE   well_type = 'OP'
GROUP BY well
ORDER BY cum_oil_million_sm3 DESC;

-- Q2. Uptime and downtime per well
SELECT  well, well_type,
        COUNT(*)                                                       AS days_in_data,
        SUM(is_online)                                                 AS days_online,
        ROUND(SUM(downtime_hrs)::numeric, 0)                           AS downtime_hrs,
        ROUND((SUM(on_stream_hrs) * 100 / (COUNT(*) * 24))::numeric, 1) AS uptime_pct
FROM    well_daily
GROUP BY well, well_type
ORDER BY uptime_pct;

-- Q3. Yearly field production and volume-weighted water cut
SELECT  EXTRACT(YEAR FROM prod_date)::int                      AS yr,
        ROUND((SUM(oil_sm3) / 1000)::numeric, 0)               AS oil_thousand_sm3,
        ROUND((SUM(water_sm3) / 1000)::numeric, 0)             AS water_thousand_sm3,
        ROUND((SUM(water_sm3) * 100
               / NULLIF(SUM(oil_sm3 + water_sm3), 0))::numeric, 1) AS water_cut_pct,
        ROUND((SUM(water_inj_sm3) / 1000)::numeric, 0)         AS water_injected_thousand_sm3
FROM    well_daily
GROUP BY 1
ORDER BY 1;

-- Q4. Peak month for each producer (window function)
WITH ranked AS (
    SELECT  well, month_start, oil_sm3,
            RANK() OVER (PARTITION BY well ORDER BY oil_sm3 DESC) AS rnk
    FROM    well_monthly
    WHERE   well_type = 'OP'
)
SELECT well, month_start AS peak_month, ROUND(oil_sm3::numeric, 0) AS peak_month_oil_sm3
FROM   ranked
WHERE  rnk = 1
ORDER BY peak_month_oil_sm3 DESC;

-- Q5. Month when each well's water cut first went above 50% and 80%
--     (FILTER is PostgreSQL's clean alternative to CASE inside an aggregate)
SELECT  well,
        MIN(month_start) FILTER (WHERE water_cut_pct >= 50) AS first_month_wc_50,
        MIN(month_start) FILTER (WHERE water_cut_pct >= 80) AS first_month_wc_80
FROM    well_monthly
WHERE   well_type = 'OP'
GROUP BY well
ORDER BY well;

-- Q6. Year-over-year change in field oil (LAG)
WITH y AS (
    SELECT EXTRACT(YEAR FROM prod_date)::int AS yr, SUM(oil_sm3) AS oil
    FROM   well_daily
    GROUP BY 1
)
SELECT yr,
       ROUND((oil / 1000)::numeric, 0) AS oil_thousand_sm3,
       ROUND(((oil - LAG(oil) OVER (ORDER BY yr)) * 100
              / NULLIF(LAG(oil) OVER (ORDER BY yr), 0))::numeric, 1) AS yoy_change_pct
FROM   y
ORDER BY yr;

-- Q7. Longest continuous shut-in (downtime) spell per producer (gaps and islands)
WITH off AS (
    SELECT well, prod_date,
           (prod_date - DATE '2000-01-01')
             - ROW_NUMBER() OVER (PARTITION BY well ORDER BY prod_date) AS grp
    FROM   well_daily
    WHERE  is_online = 0 AND well_type = 'OP'
), spells AS (
    SELECT well, MIN(prod_date) AS from_date, MAX(prod_date) AS to_date, COUNT(*) AS days
    FROM   off
    GROUP BY well, grp
)
SELECT DISTINCT ON (well) well, from_date, to_date, days
FROM   spells
ORDER BY well, days DESC;

-- Q8. Monthly field production with a 3-month moving average
SELECT  month_start,
        ROUND(SUM(oil_sm3)::numeric, 0) AS oil_sm3,
        ROUND(AVG(SUM(oil_sm3)) OVER (ORDER BY month_start
              ROWS BETWEEN 2 PRECEDING AND CURRENT ROW)::numeric, 0) AS oil_3m_moving_avg
FROM    well_monthly
WHERE   well_type = 'OP'
GROUP BY month_start
ORDER BY month_start;

-- Q9. Forecast results
SELECT well, model,
       ROUND(qi::numeric, 1)            AS qi_sm3_day,
       ROUND(di_per_month::numeric, 4)  AS di_per_month,
       ROUND(b_factor::numeric, 2)      AS b,
       ROUND(test_mape_pct::numeric, 1) AS test_mape_pct,
       ROUND((eur_oil_sm3 / 1e6)::numeric, 2) AS eur_million_sm3
FROM   decline_parameters
ORDER BY eur_oil_sm3 DESC;
