-- =====================================================================
-- 03_overview.sql
-- Part A: data quality checks (verify the known quirks before trusting
--         any numbers).
-- Part B: the headline overview (how big is the delay problem?).
--
-- How this file is run: src/02_run_analysis.py splits the file on the
-- "-- name:" lines and saves each query's result to
-- outputs/tables/<name>.csv
-- =====================================================================


-- ============================ PART A ================================

-- name: dq_row_counts
-- Question: did every row of the CSVs load, and does the clean view keep all of them?
SELECT 'flights (raw table)'   AS table_name, COUNT(*) AS row_count FROM flights
UNION ALL
SELECT 'flights_clean (view)',  COUNT(*) FROM flights_clean
UNION ALL
SELECT 'flights_valid_airports (view)', COUNT(*) FROM flights_valid_airports
UNION ALL
SELECT 'airlines',              COUNT(*) FROM airlines
UNION ALL
SELECT 'airports',              COUNT(*) FROM airports;


-- name: dq_airport_codes_by_month
-- Question (quirk 1): in which months are airport codes numeric instead of 3-letter IATA codes?
SELECT
    month,
    COUNT(*)                                        AS flights,
    SUM(CASE WHEN has_iata_codes     THEN 1 ELSE 0 END) AS flights_with_iata_codes,
    SUM(CASE WHEN NOT has_iata_codes THEN 1 ELSE 0 END) AS flights_with_numeric_codes
FROM flights_clean
GROUP BY month
ORDER BY month;


-- name: dq_cause_columns
-- Question (quirk 2): are the delay-cause columns filled only for flights
-- arriving 15+ minutes late, and do the causes add up to the arrival delay?
-- (Reads the RAW table, because the clean view has already turned NULLs into 0.)
SELECT
    CASE WHEN arrival_delay >= 15 THEN 'Arrived 15+ min late'
         ELSE 'Arrived < 15 min late' END                       AS flight_group,
    COUNT(*)                                                    AS flights,
    SUM(CASE WHEN airline_delay IS NOT NULL THEN 1 ELSE 0 END)  AS flights_with_cause_data,
    SUM(CASE WHEN airline_delay IS NOT NULL
              AND air_system_delay + security_delay + airline_delay
                + late_aircraft_delay + weather_delay = arrival_delay
             THEN 1 ELSE 0 END)                                 AS causes_sum_to_arrival_delay
FROM flights
WHERE cancelled = 0
  AND diverted  = 0
GROUP BY 1
ORDER BY 1;


-- name: dq_missing_arrival_delay
-- Question (quirk 3): do cancelled and diverted flights have missing arrival delay,
-- and do completed flights always have one?
SELECT
    CASE WHEN cancelled = 1 THEN 'Cancelled'
         WHEN diverted  = 1 THEN 'Diverted'
         ELSE 'Completed' END                                   AS flight_status,
    COUNT(*)                                                    AS flights,
    SUM(CASE WHEN arrival_delay IS NULL THEN 1 ELSE 0 END)      AS missing_arrival_delay,
    SUM(CASE WHEN airline_delay IS NOT NULL THEN 1 ELSE 0 END)  AS has_cause_data,
    SUM(CASE WHEN cancellation_reason IS NOT NULL THEN 1 ELSE 0 END) AS has_cancellation_reason
FROM flights
GROUP BY 1
ORDER BY 1;


-- name: dq_same_time_aircraft_ties
-- Question: how often does one aircraft have two completed flights with the SAME
-- scheduled departure on the same day? (Matters for ordering flights in 08_late_aircraft_chain.sql.)
WITH ties AS (
    SELECT tail_number, flight_date, scheduled_departure, COUNT(*) AS flights
    FROM flights_clean
    WHERE is_completed
      AND tail_number IS NOT NULL
    GROUP BY tail_number, flight_date, scheduled_departure
    HAVING COUNT(*) > 1
)
SELECT
    COUNT(*)                                                       AS tie_groups,
    COALESCE(SUM(flights), 0)::BIGINT                              AS flights_in_ties,
    ROUND(100.0 * COALESCE(SUM(flights), 0)
          / (SELECT COUNT(*) FROM flights_clean WHERE is_completed), 3) AS pct_of_completed_flights
FROM ties;


-- ============================ PART B ================================

-- name: overview_kpis
-- Question: how big is the delay problem across all 2015 flights?
SELECT
    COUNT(*)                                                     AS total_flights,
    SUM(CASE WHEN is_completed THEN 1 ELSE 0 END)                AS completed_flights,
    SUM(is_delayed)                                              AS delayed_flights,
    ROUND(100.0 * AVG(is_delayed), 2)                            AS delay_rate_pct,      -- delayed / completed
    SUM(CASE WHEN is_cancelled THEN 1 ELSE 0 END)                AS cancelled_flights,
    ROUND(100.0 * AVG(CASE WHEN is_cancelled THEN 1 ELSE 0 END), 2) AS cancel_rate_pct,  -- cancelled / all
    SUM(CASE WHEN is_diverted THEN 1 ELSE 0 END)                 AS diverted_flights,
    ROUND(100.0 * AVG(CASE WHEN is_diverted THEN 1 ELSE 0 END), 2)  AS divert_rate_pct,
    ROUND(AVG(CASE WHEN is_delayed = 1 THEN arrival_delay END), 1)  AS avg_delay_of_delayed_min,
    SUM(CASE WHEN is_delayed = 1 THEN arrival_delay ELSE 0 END)  AS total_delay_minutes_of_delayed
FROM flights_clean;


-- name: overview_monthly
-- Question: how does the delay and cancellation rate change month by month?
SELECT
    month,
    COUNT(*)                                                     AS total_flights,
    SUM(is_delayed)                                              AS delayed_flights,
    ROUND(100.0 * AVG(is_delayed), 2)                            AS delay_rate_pct,
    ROUND(100.0 * AVG(CASE WHEN is_cancelled THEN 1 ELSE 0 END), 2) AS cancel_rate_pct,
    ROUND(AVG(CASE WHEN is_delayed = 1 THEN arrival_delay END), 1)  AS avg_delay_of_delayed_min
FROM flights_clean
GROUP BY month
ORDER BY month;


-- name: overview_delay_buckets
-- Question: when a flight is delayed, how long is the delay usually?
SELECT
    delay_bucket,
    COUNT(*)                                                     AS flights,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2)           AS pct_of_completed_flights
FROM flights_clean
WHERE is_completed
GROUP BY delay_bucket
ORDER BY delay_bucket;
