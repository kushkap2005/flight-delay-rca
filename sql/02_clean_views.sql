-- =====================================================================
-- 02_clean_views.sql
-- Builds one clean, analysis-ready version of the flights table.
-- Every analysis file (03-09) reads from these views, never from the raw
-- table, so all analyses use the same definitions.
--
-- Run by: src/01_setup_database.py (after the CSVs are loaded)
--
-- Key definitions used in the whole project:
--   * completed flight = not cancelled and not diverted
--   * delayed flight   = completed flight with arrival_delay >= 15 minutes
--                        (the standard US Department of Transportation definition)
--   * delay rate       = delayed flights / completed flights
-- =====================================================================

DROP MATERIALIZED VIEW IF EXISTS flights_clean CASCADE;

-- A MATERIALIZED view stores its result on disk like a table. We use it
-- because every analysis query reads these 5.8M rows; computing the
-- derived columns once makes every later query faster.
CREATE MATERIALIZED VIEW flights_clean AS
SELECT
    -- ---- When ----
    f.month,
    f.day,
    f.day_of_week,
    MAKE_DATE(f.year, f.month, f.day)            AS flight_date,
    CASE f.day_of_week
        WHEN 1 THEN '1-Mon' WHEN 2 THEN '2-Tue' WHEN 3 THEN '3-Wed'
        WHEN 4 THEN '4-Thu' WHEN 5 THEN '5-Fri' WHEN 6 THEN '6-Sat'
        WHEN 7 THEN '7-Sun'
    END                                          AS day_name,
    f.scheduled_departure,
    f.scheduled_departure / 100                  AS dep_hour,   -- integer division: 1430 -> 14
    CASE
        WHEN f.scheduled_departure / 100 BETWEEN 5  AND 11 THEN '1-Morning (05-11)'
        WHEN f.scheduled_departure / 100 BETWEEN 12 AND 16 THEN '2-Afternoon (12-16)'
        WHEN f.scheduled_departure / 100 BETWEEN 17 AND 21 THEN '3-Evening (17-21)'
        ELSE                                                    '4-Night (22-04)'
    END                                          AS time_band,

    -- ---- Who and where ----
    f.airline,
    a.airline                                    AS airline_name,
    f.flight_number,
    f.tail_number,
    f.origin_airport,
    f.destination_airport,
    f.origin_airport || '-' || f.destination_airport AS route,
    -- TRUE when both airports use normal 3-letter IATA codes.
    -- FALSE for October 2015, which uses numeric airport IDs.
    (f.origin_airport ~ '^[A-Z]{3}$' AND f.destination_airport ~ '^[A-Z]{3}$')
                                                 AS has_iata_codes,
    f.distance,

    -- ---- What happened ----
    (f.cancelled = 1)                            AS is_cancelled,
    (f.diverted  = 1)                            AS is_diverted,
    (f.cancelled = 0 AND f.diverted = 0)         AS is_completed,
    f.departure_delay,
    f.arrival_delay,

    -- 1 = delayed, 0 = on time, NULL = cancelled/diverted (no arrival delay).
    -- Using 1/0 means AVG(is_delayed) directly gives the delay rate.
    CASE
        WHEN f.arrival_delay IS NULL THEN NULL
        WHEN f.arrival_delay >= 15   THEN 1
        ELSE 0
    END                                          AS is_delayed,

    CASE
        WHEN f.arrival_delay IS NULL THEN NULL
        WHEN f.arrival_delay <  15   THEN '0-On time (<15 min)'
        WHEN f.arrival_delay <  60   THEN '1-Short (15-59 min)'
        WHEN f.arrival_delay < 180   THEN '2-Long (1-3 hours)'
        ELSE                              '3-Very long (3+ hours)'
    END                                          AS delay_bucket,

    f.cancellation_reason,
    CASE f.cancellation_reason
        WHEN 'A' THEN 'Airline'
        WHEN 'B' THEN 'Weather'
        WHEN 'C' THEN 'Air system'
        WHEN 'D' THEN 'Security'
    END                                          AS cancellation_reason_name,

    -- ---- Delay causes (minutes) ----
    -- NULL means "no minutes reported for this cause", so we turn NULL into 0.
    -- That way SUM() and AVG() over all flights work without surprises.
    COALESCE(f.airline_delay, 0)                 AS airline_delay,
    COALESCE(f.late_aircraft_delay, 0)           AS late_aircraft_delay,
    COALESCE(f.air_system_delay, 0)              AS air_system_delay,
    COALESCE(f.weather_delay, 0)                 AS weather_delay,
    COALESCE(f.security_delay, 0)                AS security_delay
FROM flights f
LEFT JOIN airlines a
       ON a.iata_code = f.airline;


-- Airport-level analysis view.
-- Business question: which flights can we trust for airport-level analysis?
-- Answer: only flights with real 3-letter airport codes. This removes
-- October 2015, whose airport codes are numeric and cannot be matched to
-- airports.csv. Airline and time analyses still use all 12 months.
CREATE VIEW flights_valid_airports AS
SELECT *
FROM flights_clean
WHERE has_iata_codes;
