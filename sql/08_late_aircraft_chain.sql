-- =====================================================================
-- 08_late_aircraft_chain.sql
-- The core root-cause story: one early delay spreads to later flights.
--
-- An aircraft (identified by tail_number) flies several legs a day.
-- If leg 1 arrives late, leg 2 departs late, which can make leg 3 late,
-- and so on. Airlines report this knock-on part as "late aircraft delay".
--
-- Three views of the chain:
--   1. By hour of day: does late-aircraft delay grow from morning to evening?
--   2. By leg number:  does it grow with each flight the aircraft has flown today?
--   3. Previous leg:   is a flight more likely to be delayed when the same
--                      aircraft's previous flight that day was delayed?
-- Uses all 12 months (no airport codes needed).
--
-- Data note: 597 aircraft-days have two flights with the same tail number
-- and the same scheduled departure time (1,194 flights, 0.02% of completed
-- flights). We break those ties by airline and flight number so the result
-- is the same every time the query runs.
-- =====================================================================


-- name: chain_by_hour
-- Question: how does late-aircraft delay grow from morning to evening,
-- compared with the airline's own (direct) delay?
SELECT
    dep_hour,
    SUM(CASE WHEN is_completed THEN 1 ELSE 0 END)                  AS completed_flights,
    ROUND(100.0 * AVG(is_delayed), 2)                              AS delay_rate_pct,
    -- Average minutes per completed flight (delayed and on-time flights together)
    ROUND(AVG(CASE WHEN is_completed THEN late_aircraft_delay END), 2) AS late_aircraft_min_per_flight,
    ROUND(AVG(CASE WHEN is_completed THEN airline_delay END), 2)       AS airline_min_per_flight,
    ROUND(AVG(CASE WHEN is_completed THEN air_system_delay + weather_delay + security_delay END), 2) AS external_min_per_flight,
    -- Share of this hour's delay minutes that are late-aircraft minutes
    ROUND(100.0 * SUM(late_aircraft_delay)
          / NULLIF(SUM(airline_delay + late_aircraft_delay + air_system_delay + weather_delay + security_delay), 0), 1)
                                                                   AS late_aircraft_pct_of_minutes
FROM flights_clean
GROUP BY dep_hour
ORDER BY dep_hour;


-- name: chain_by_leg
-- Question: does the delay rate rise with each flight an aircraft has already flown that day?
WITH legs AS (
    SELECT
        is_delayed,
        late_aircraft_delay,
        -- Number each aircraft's flights within the day: 1st flight, 2nd flight, ...
        ROW_NUMBER() OVER (
            PARTITION BY tail_number, flight_date
            ORDER BY scheduled_departure, airline, flight_number  -- tie-breakers make the order repeatable
        ) AS leg_number
    FROM flights_clean
    WHERE is_completed
      AND tail_number IS NOT NULL
)
SELECT
    CASE WHEN leg_number >= 6 THEN '6+' ELSE leg_number::TEXT END   AS leg_of_day,
    COUNT(*)                                                       AS completed_flights,
    ROUND(100.0 * AVG(is_delayed), 2)                              AS delay_rate_pct,
    ROUND(AVG(late_aircraft_delay), 2)                             AS late_aircraft_min_per_flight
FROM legs
GROUP BY 1
ORDER BY 1;


-- name: chain_previous_leg
-- Question: if an aircraft's previous flight that day arrived 15+ minutes late,
-- how likely is its next flight to be delayed too?
WITH legs AS (
    SELECT
        is_delayed,
        -- LAG looks back one row: the same aircraft's previous flight that day
        LAG(is_delayed) OVER (
            PARTITION BY tail_number, flight_date
            ORDER BY scheduled_departure, airline, flight_number  -- tie-breakers make the order repeatable
        ) AS previous_leg_delayed
    FROM flights_clean
    WHERE is_completed
      AND tail_number IS NOT NULL
)
SELECT
    CASE previous_leg_delayed
        WHEN 1 THEN 'Previous flight delayed'
        WHEN 0 THEN 'Previous flight on time'
    END                                                            AS previous_leg_status,
    COUNT(*)                                                       AS flights,
    SUM(is_delayed)                                                AS delayed_flights,
    ROUND(100.0 * AVG(is_delayed), 2)                              AS delay_rate_pct
FROM legs
WHERE previous_leg_delayed IS NOT NULL   -- first flight of the day has no previous flight
GROUP BY 1
ORDER BY 1;
