-- =====================================================================
-- 07_time_patterns.sql
-- When do delays happen? By hour of scheduled departure, day of week
-- and month. Uses all 12 months.
-- =====================================================================


-- name: time_by_hour
-- Question: how does the delay rate build up through the day?
SELECT
    dep_hour,
    COUNT(*)                                                       AS total_flights,
    SUM(CASE WHEN is_completed THEN 1 ELSE 0 END)                  AS completed_flights,
    ROUND(100.0 * AVG(is_delayed), 2)                              AS delay_rate_pct,
    ROUND(AVG(CASE WHEN is_completed THEN arrival_delay END), 1)   AS avg_arrival_delay_min
FROM flights_clean
GROUP BY dep_hour
ORDER BY dep_hour;


-- name: time_by_band
-- Question: how different are morning, afternoon, evening and night departures?
SELECT
    time_band,
    COUNT(*)                                                       AS total_flights,
    SUM(is_delayed)                                                AS delayed_flights,
    ROUND(100.0 * AVG(is_delayed), 2)                              AS delay_rate_pct
FROM flights_clean
GROUP BY time_band
ORDER BY time_band;


-- name: time_by_weekday
-- Question: which days of the week are worst for delays?
SELECT
    day_name,
    COUNT(*)                                                       AS total_flights,
    ROUND(100.0 * AVG(is_delayed), 2)                              AS delay_rate_pct,
    ROUND(100.0 * AVG(CASE WHEN is_cancelled THEN 1 ELSE 0 END), 2) AS cancel_rate_pct
FROM flights_clean
GROUP BY day_name
ORDER BY day_name;


-- name: time_by_month
-- Question: which months are worst, and does the cause mix change with the season?
SELECT
    month,
    COUNT(*)                                                       AS total_flights,
    ROUND(100.0 * AVG(is_delayed), 2)                              AS delay_rate_pct,
    ROUND(100.0 * SUM(late_aircraft_delay) / SUM(airline_delay + late_aircraft_delay + air_system_delay + weather_delay + security_delay), 1) AS late_aircraft_pct,
    ROUND(100.0 * SUM(airline_delay)       / SUM(airline_delay + late_aircraft_delay + air_system_delay + weather_delay + security_delay), 1) AS airline_pct,
    ROUND(100.0 * SUM(air_system_delay)    / SUM(airline_delay + late_aircraft_delay + air_system_delay + weather_delay + security_delay), 1) AS air_system_pct,
    ROUND(100.0 * SUM(weather_delay)       / SUM(airline_delay + late_aircraft_delay + air_system_delay + weather_delay + security_delay), 1) AS weather_pct
FROM flights_clean
GROUP BY month
ORDER BY month;
