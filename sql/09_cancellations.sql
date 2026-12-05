-- =====================================================================
-- 09_cancellations.sql
-- Cancellations are analysed separately from delays: a cancelled flight
-- has no arrival delay and no delay-cause minutes, only a reason code
-- (A = Airline, B = Weather, C = Air system, D = Security).
-- Uses all 12 months.
-- =====================================================================


-- name: cancel_by_reason
-- Question: why are flights cancelled?
SELECT
    cancellation_reason,
    cancellation_reason_name,
    COUNT(*)                                                       AS cancelled_flights,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2)             AS pct_of_cancellations
FROM flights_clean
WHERE is_cancelled
GROUP BY cancellation_reason, cancellation_reason_name
ORDER BY cancelled_flights DESC;


-- name: cancel_by_airline
-- Question: which airlines cancel the most, and how much of it is their own doing (reason A)?
SELECT
    airline,
    airline_name,
    COUNT(*)                                                                AS total_flights,
    SUM(CASE WHEN is_cancelled THEN 1 ELSE 0 END)                           AS cancelled_flights,
    ROUND(100.0 * AVG(CASE WHEN is_cancelled THEN 1 ELSE 0 END), 2)         AS cancel_rate_pct,
    ROUND(100.0 * AVG(CASE WHEN cancellation_reason = 'A' THEN 1 ELSE 0 END), 2) AS airline_caused_cancel_rate_pct,
    ROUND(100.0 * SUM(CASE WHEN cancellation_reason = 'A' THEN 1 ELSE 0 END)
          / NULLIF(SUM(CASE WHEN is_cancelled THEN 1 ELSE 0 END), 0), 1)    AS airline_reason_pct_of_cancellations
FROM flights_clean
GROUP BY airline, airline_name
ORDER BY cancel_rate_pct DESC;


-- name: cancel_by_month
-- Question: in which months do cancellations spike, and for what reason?
SELECT
    month,
    COUNT(*)                                                                AS total_flights,
    SUM(CASE WHEN is_cancelled THEN 1 ELSE 0 END)                           AS cancelled_flights,
    ROUND(100.0 * AVG(CASE WHEN is_cancelled THEN 1 ELSE 0 END), 2)         AS cancel_rate_pct,
    SUM(CASE WHEN cancellation_reason = 'A' THEN 1 ELSE 0 END)              AS airline_cancellations,
    SUM(CASE WHEN cancellation_reason = 'B' THEN 1 ELSE 0 END)              AS weather_cancellations,
    SUM(CASE WHEN cancellation_reason = 'C' THEN 1 ELSE 0 END)              AS air_system_cancellations,
    SUM(CASE WHEN cancellation_reason = 'D' THEN 1 ELSE 0 END)              AS security_cancellations
FROM flights_clean
GROUP BY month
ORDER BY month;
