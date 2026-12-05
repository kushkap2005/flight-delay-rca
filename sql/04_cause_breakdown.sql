-- =====================================================================
-- 04_cause_breakdown.sql
-- Where do delay minutes come from? A Pareto view of the five causes,
-- and a split into what airlines can and cannot control.
--
-- Only delayed flights (arrival 15+ min late) carry cause minutes, so
-- these totals cover delayed flights only.
--
-- Controllability (how we group the causes):
--   * Airline delay        -> controllable: crew, maintenance, cleaning,
--                             baggage, fuelling - all inside the airline.
--   * Late aircraft delay  -> controllable (knock-on): the plane arrived late
--                             from its previous flight. The FIRST delay could
--                             have had any cause, but the airline decides how
--                             tight its schedule is and how much buffer and
--                             spare capacity it keeps, so it can limit how
--                             far one delay spreads.
--   * Weather, Air system, Security -> external: outside the airline's
--                             direct control.
--
-- CAUTION when presenting: these groups are based on how delays were
-- CODED, not on proven controllability. Say "72% of delay minutes are coded
-- as late-aircraft or airline causes", not "72% is controllable":
--   * late-aircraft delay can start with weather or air traffic earlier
--     in the day;
--   * the WEATHER code covers only extreme weather. Ordinary weather is
--     mostly coded as air system (NAS), so weather's true impact is larger
--     than the weather code shows.
-- =====================================================================


-- name: cause_pareto
-- Question: which causes explain most of the delay minutes (the Pareto "vital few")?
WITH cause_totals AS (
    -- Turn the five cause columns into five rows (one row per cause).
    SELECT 'Late aircraft' AS cause, 'Controllable (knock-on)' AS cause_group, SUM(late_aircraft_delay) AS delay_minutes FROM flights_clean
    UNION ALL
    SELECT 'Airline',         'Controllable (direct)',  SUM(airline_delay)    FROM flights_clean
    UNION ALL
    SELECT 'Air system',      'External',               SUM(air_system_delay) FROM flights_clean
    UNION ALL
    SELECT 'Weather',         'External',               SUM(weather_delay)    FROM flights_clean
    UNION ALL
    SELECT 'Security',        'External',               SUM(security_delay)   FROM flights_clean
)
SELECT
    cause,
    cause_group,
    delay_minutes,
    ROUND(100.0 * delay_minutes / SUM(delay_minutes) OVER (), 2)       AS pct_of_delay_minutes,
    -- Running total, biggest cause first: this is the Pareto line.
    ROUND(100.0 * SUM(delay_minutes) OVER (ORDER BY delay_minutes DESC)
                / SUM(delay_minutes) OVER (), 2)                       AS cumulative_pct
FROM cause_totals
ORDER BY delay_minutes DESC;


-- name: cause_controllable_split
-- Question: what share of delay minutes is controllable by airlines vs external?
WITH totals AS (
    SELECT
        SUM(airline_delay)                                     AS airline_min,
        SUM(late_aircraft_delay)                               AS late_aircraft_min,
        SUM(air_system_delay + weather_delay + security_delay) AS external_min
    FROM flights_clean
)
SELECT 'Controllable - airline (direct)'        AS cause_group, airline_min       AS delay_minutes,
       ROUND(100.0 * airline_min       / (airline_min + late_aircraft_min + external_min), 2) AS pct_of_delay_minutes
FROM totals
UNION ALL
SELECT 'Controllable - late aircraft (knock-on)', late_aircraft_min,
       ROUND(100.0 * late_aircraft_min / (airline_min + late_aircraft_min + external_min), 2)
FROM totals
UNION ALL
SELECT 'External - weather, air system, security', external_min,
       ROUND(100.0 * external_min      / (airline_min + late_aircraft_min + external_min), 2)
FROM totals;


-- name: cause_by_delay_bucket
-- Question: do short and long delays have different causes?
SELECT
    delay_bucket,
    COUNT(*)                                                                   AS delayed_flights,
    ROUND(100.0 * SUM(late_aircraft_delay) / SUM(arrival_delay), 1)            AS late_aircraft_pct,
    ROUND(100.0 * SUM(airline_delay)       / SUM(arrival_delay), 1)            AS airline_pct,
    ROUND(100.0 * SUM(air_system_delay)    / SUM(arrival_delay), 1)            AS air_system_pct,
    ROUND(100.0 * SUM(weather_delay)       / SUM(arrival_delay), 1)            AS weather_pct,
    ROUND(100.0 * SUM(security_delay)      / SUM(arrival_delay), 1)            AS security_pct
FROM flights_clean
WHERE is_delayed = 1
GROUP BY delay_bucket
ORDER BY delay_bucket;
