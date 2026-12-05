-- =====================================================================
-- 06_airport_analysis.sql
-- Airport and route hotspots.
--
-- IMPORTANT: uses flights_valid_airports, which excludes October 2015
-- (numeric airport codes there cannot be matched to airport names).
-- Airports are measured on their DEPARTING flights (origin airport):
-- a flight counts as delayed if it arrived at its destination 15+ min late.
-- =====================================================================


-- name: airport_top20
-- Question: among the 20 busiest airports, which have the highest delay rate,
-- and is each one weather-heavy or air-system-heavy?
WITH per_airport AS (
    SELECT
        origin_airport                                    AS airport_code,
        COUNT(*)                                          AS departures,
        SUM(is_delayed)                                   AS delayed_flights,
        AVG(is_delayed)                                   AS delay_rate,
        SUM(airline_delay)                                AS airline_min,
        SUM(late_aircraft_delay)                          AS late_aircraft_min,
        SUM(air_system_delay)                             AS air_system_min,
        SUM(weather_delay)                                AS weather_min,
        SUM(security_delay)                               AS security_min
    FROM flights_valid_airports
    GROUP BY origin_airport
),
top20 AS (
    -- Busiest = most departures. Keep the 20 largest airports.
    SELECT *,
           airline_min + late_aircraft_min + air_system_min + weather_min + security_min AS total_cause_min
    FROM per_airport
    ORDER BY departures DESC
    LIMIT 20
),
national AS (
    -- National cause shares (all valid-airport flights) as a benchmark.
    SELECT
        1.0 * SUM(weather_delay)    / SUM(airline_delay + late_aircraft_delay + air_system_delay + weather_delay + security_delay) AS weather_share,
        1.0 * SUM(air_system_delay) / SUM(airline_delay + late_aircraft_delay + air_system_delay + weather_delay + security_delay) AS air_system_share
    FROM flights_valid_airports
)
SELECT
    t.airport_code,
    ap.airport                                                     AS airport_name,
    ap.city,
    ap.state,
    t.departures,
    t.delayed_flights,
    ROUND(100.0 * t.delay_rate, 2)                                 AS delay_rate_pct,
    ROUND(100.0 * t.airline_min       / t.total_cause_min, 1)      AS airline_pct,
    ROUND(100.0 * t.late_aircraft_min / t.total_cause_min, 1)      AS late_aircraft_pct,
    ROUND(100.0 * t.air_system_min    / t.total_cause_min, 1)      AS air_system_pct,
    ROUND(100.0 * t.weather_min       / t.total_cause_min, 1)      AS weather_pct,
    ROUND(100.0 * t.security_min      / t.total_cause_min, 1)      AS security_pct,
    -- Label: compare this airport's external-cause shares with the national share.
    CASE
        WHEN 1.0 * t.weather_min / t.total_cause_min > n.weather_share
         AND 1.0 * t.air_system_min / t.total_cause_min > n.air_system_share THEN 'Weather and air-system heavy'
        WHEN 1.0 * t.weather_min / t.total_cause_min > n.weather_share       THEN 'Weather heavy'
        WHEN 1.0 * t.air_system_min / t.total_cause_min > n.air_system_share THEN 'Air-system heavy'
        ELSE 'Neither (mostly airline / late aircraft)'
    END                                                            AS external_profile,
    RANK() OVER (ORDER BY t.delay_rate DESC)                       AS rank_delay_rate
FROM top20 t
CROSS JOIN national n
LEFT JOIN airports ap
       ON ap.iata_code = t.airport_code
ORDER BY t.delay_rate DESC;


-- name: airport_national_benchmark
-- Question: what are the national cause shares the airport labels are compared against?
SELECT
    COUNT(*)                                                       AS flights,
    ROUND(100.0 * AVG(is_delayed), 2)                              AS delay_rate_pct,
    ROUND(100.0 * SUM(weather_delay)    / SUM(airline_delay + late_aircraft_delay + air_system_delay + weather_delay + security_delay), 1) AS weather_pct,
    ROUND(100.0 * SUM(air_system_delay) / SUM(airline_delay + late_aircraft_delay + air_system_delay + weather_delay + security_delay), 1) AS air_system_pct
FROM flights_valid_airports;


-- name: route_worst15
-- Question: which routes have the highest delay rate?
-- Only routes with at least 1,000 completed flights, so tiny routes with a
-- handful of bad days do not top the list by chance.
SELECT
    route,
    origin_airport,
    destination_airport,
    COUNT(*)                                                       AS completed_flights,
    SUM(is_delayed)                                                AS delayed_flights,
    ROUND(100.0 * AVG(is_delayed), 2)                              AS delay_rate_pct,
    ROUND(AVG(CASE WHEN is_delayed = 1 THEN arrival_delay END), 1) AS avg_delay_of_delayed_min,
    ROUND(100.0 * SUM(airline_delay + late_aircraft_delay)
          / NULLIF(SUM(airline_delay + late_aircraft_delay + air_system_delay + weather_delay + security_delay), 0), 1)
                                                                   AS controllable_pct
FROM flights_valid_airports
WHERE is_completed
GROUP BY route, origin_airport, destination_airport
HAVING COUNT(*) >= 1000
ORDER BY AVG(is_delayed) DESC
LIMIT 15;
