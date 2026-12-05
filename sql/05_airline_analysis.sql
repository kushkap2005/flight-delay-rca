-- =====================================================================
-- 05_airline_analysis.sql
-- How do the 14 airlines compare on delays, and how much of each
-- airline's delay is within its own control?
-- Uses all 12 months (airline codes are fine in October).
-- =====================================================================


-- name: airline_summary
-- Question: which airlines have the highest delay rate, and which have the
-- most controllable delay (as a share of their delay minutes, and per flight flown)?
WITH per_airline AS (
    SELECT
        airline,
        airline_name,
        COUNT(*)                                          AS total_flights,
        SUM(CASE WHEN is_completed THEN 1 ELSE 0 END)     AS completed_flights,
        SUM(is_delayed)                                   AS delayed_flights,
        AVG(is_delayed)                                   AS delay_rate,
        AVG(CASE WHEN is_delayed = 1 THEN arrival_delay END) AS avg_delay_of_delayed,
        SUM(airline_delay)                                AS airline_min,
        SUM(late_aircraft_delay)                          AS late_aircraft_min,
        SUM(air_system_delay)                             AS air_system_min,
        SUM(weather_delay)                                AS weather_min,
        SUM(security_delay)                               AS security_min
    FROM flights_clean
    GROUP BY airline, airline_name
),
with_shares AS (
    SELECT
        *,
        airline_min + late_aircraft_min + air_system_min + weather_min + security_min AS total_cause_min,
        airline_min + late_aircraft_min                                               AS controllable_min
    FROM per_airline
)
SELECT
    airline,
    airline_name,
    total_flights,
    completed_flights,
    delayed_flights,
    ROUND(100.0 * delay_rate, 2)                                   AS delay_rate_pct,
    ROUND(avg_delay_of_delayed, 1)                                 AS avg_delay_of_delayed_min,
    -- Cause mix: share of this airline's delay minutes from each cause
    ROUND(100.0 * airline_min       / total_cause_min, 1)          AS airline_pct,
    ROUND(100.0 * late_aircraft_min / total_cause_min, 1)          AS late_aircraft_pct,
    ROUND(100.0 * air_system_min    / total_cause_min, 1)          AS air_system_pct,
    ROUND(100.0 * weather_min       / total_cause_min, 1)          AS weather_pct,
    ROUND(100.0 * security_min      / total_cause_min, 1)          AS security_pct,
    ROUND(100.0 * controllable_min  / total_cause_min, 1)          AS controllable_pct,
    -- Size-adjusted measure: controllable delay minutes per completed flight.
    -- This is fairer than total minutes, because big airlines naturally have more minutes.
    ROUND(1.0 * controllable_min / completed_flights, 2)           AS controllable_min_per_flight,
    ROUND(1.0 * airline_min / completed_flights, 2)                AS airline_min_per_flight,        -- direct part
    ROUND(1.0 * late_aircraft_min / completed_flights, 2)          AS late_aircraft_min_per_flight,  -- knock-on part
    RANK() OVER (ORDER BY delay_rate DESC)                         AS rank_delay_rate,
    RANK() OVER (ORDER BY 1.0 * controllable_min / total_cause_min DESC)   AS rank_controllable_share,
    RANK() OVER (ORDER BY 1.0 * controllable_min / completed_flights DESC) AS rank_controllable_per_flight
FROM with_shares
ORDER BY controllable_min_per_flight DESC;
