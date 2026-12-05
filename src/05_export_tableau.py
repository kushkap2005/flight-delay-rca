"""
05_export_tableau.py

Step 5 of the pipeline. Exports small, clean summary tables as CSV files into
data/processed/ for the Tableau Public dashboards (see docs/TABLEAU_GUIDE.md).

Why summaries instead of the 5.8M-row table?
  * Tableau Public works much faster with a few thousand rows.
  * Every row is already aggregated by airline + month (+ hour / airport),
    so the dashboard filters for airline and month still work.

Each table stores COUNTS and MINUTES, not percentages. Percentages are then
calculated inside Tableau (e.g. SUM(delayed) / SUM(completed)), which keeps
them correct when you filter or group.
"""

import pandas as pd

from db import PROCESSED_DIR, get_engine, run_query

EXPORTS = {
    # ------------------------------------------------------------------
    "kpi_airline_month.csv": """
        -- Business question: what are the headline KPIs (flights, delays, cancellations,
        -- delay minutes) for every airline in every month?
        SELECT
            airline,
            airline_name,
            month,
            COUNT(*)                                          AS total_flights,
            SUM(CASE WHEN is_completed THEN 1 ELSE 0 END)     AS completed_flights,
            COALESCE(SUM(is_delayed), 0)                      AS delayed_flights,
            SUM(CASE WHEN is_cancelled THEN 1 ELSE 0 END)     AS cancelled_flights,
            SUM(CASE WHEN is_diverted  THEN 1 ELSE 0 END)     AS diverted_flights,
            SUM(CASE WHEN is_delayed = 1 THEN arrival_delay ELSE 0 END) AS delay_minutes_of_delayed,
            SUM(late_aircraft_delay)                          AS late_aircraft_min,
            SUM(airline_delay)                                AS airline_min,
            SUM(air_system_delay)                             AS air_system_min,
            SUM(weather_delay)                                AS weather_min,
            SUM(security_delay)                               AS security_min
        FROM flights_clean
        GROUP BY airline, airline_name, month
        ORDER BY airline, month
    """,
    # ------------------------------------------------------------------
    "cause_airline_month_long.csv": """
        -- Business question: how many delay minutes did each cause create, for each airline
        -- and month? (Long format = one row per cause, which is easiest for Tableau charts.)
        WITH base AS (
            SELECT airline, airline_name, month,
                   SUM(late_aircraft_delay) AS late_aircraft,
                   SUM(airline_delay)       AS airline_d,
                   SUM(air_system_delay)    AS air_system,
                   SUM(weather_delay)       AS weather,
                   SUM(security_delay)      AS security
            FROM flights_clean
            GROUP BY airline, airline_name, month
        )
        SELECT airline, airline_name, month, 'Late aircraft' AS cause, 'Controllable' AS cause_group, late_aircraft AS delay_minutes FROM base
        UNION ALL
        SELECT airline, airline_name, month, 'Airline',      'Controllable', airline_d  FROM base
        UNION ALL
        SELECT airline, airline_name, month, 'Air system',   'External',     air_system FROM base
        UNION ALL
        SELECT airline, airline_name, month, 'Weather',      'External',     weather    FROM base
        UNION ALL
        SELECT airline, airline_name, month, 'Security',     'External',     security   FROM base
        ORDER BY airline, month, cause
    """,
    # ------------------------------------------------------------------
    "hourly_airline_month.csv": """
        -- Business question: how do delays and late-aircraft minutes build up by hour of day,
        -- for each airline and month?
        SELECT
            airline,
            airline_name,
            month,
            dep_hour,
            time_band,
            SUM(CASE WHEN is_completed THEN 1 ELSE 0 END)     AS completed_flights,
            COALESCE(SUM(is_delayed), 0)                      AS delayed_flights,
            SUM(late_aircraft_delay)                          AS late_aircraft_min,
            SUM(airline_delay)                                AS airline_min,
            SUM(air_system_delay + weather_delay + security_delay) AS external_min
        FROM flights_clean
        GROUP BY airline, airline_name, month, dep_hour, time_band
        ORDER BY airline, month, dep_hour
    """,
    # ------------------------------------------------------------------
    "airport_airline_month.csv": """
        -- Business question: which departure airports have the most delays and which causes
        -- dominate there, for each airline and month? (October excluded: numeric airport codes.)
        SELECT
            f.origin_airport                                  AS airport_code,
            ap.airport                                        AS airport_name,
            ap.city,
            ap.state,
            ap.latitude,
            ap.longitude,
            f.airline,
            f.airline_name,
            f.month,
            SUM(CASE WHEN f.is_completed THEN 1 ELSE 0 END)   AS completed_flights,
            COALESCE(SUM(f.is_delayed), 0)                    AS delayed_flights,
            SUM(f.late_aircraft_delay)                        AS late_aircraft_min,
            SUM(f.airline_delay)                              AS airline_min,
            SUM(f.air_system_delay)                           AS air_system_min,
            SUM(f.weather_delay)                              AS weather_min,
            SUM(f.security_delay)                             AS security_min
        FROM flights_valid_airports f
        LEFT JOIN airports ap
               ON ap.iata_code = f.origin_airport
        GROUP BY f.origin_airport, ap.airport, ap.city, ap.state, ap.latitude, ap.longitude,
                 f.airline, f.airline_name, f.month
        ORDER BY airport_code, airline, month
    """,
    # ------------------------------------------------------------------
    "routes.csv": """
        -- Business question: what is the delay rate of every route with at least
        -- 1,000 completed flights? (October excluded: numeric airport codes.)
        SELECT
            route,
            origin_airport,
            destination_airport,
            COUNT(*)                                          AS completed_flights,
            COALESCE(SUM(is_delayed), 0)                      AS delayed_flights
        FROM flights_valid_airports
        WHERE is_completed
        GROUP BY route, origin_airport, destination_airport
        HAVING COUNT(*) >= 1000
        ORDER BY route
    """,
    # ------------------------------------------------------------------
    "cancellations_airline_month.csv": """
        -- Business question: how many flights were cancelled, for which reason,
        -- by airline and month?
        SELECT
            airline,
            airline_name,
            month,
            cancellation_reason_name                          AS reason,
            COUNT(*)                                          AS cancelled_flights
        FROM flights_clean
        WHERE is_cancelled
        GROUP BY airline, airline_name, month, cancellation_reason_name
        ORDER BY airline, month, reason
    """,
}


def main():
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    engine = get_engine()
    for file_name, sql in EXPORTS.items():
        df = run_query(engine, sql)
        df.to_csv(PROCESSED_DIR / file_name, index=False)
        print(f"  exported data/processed/{file_name:<34} {len(df):>6,} rows, {len(df.columns)} columns")

    # Quick consistency check: the KPI export must add up to the full dataset.
    kpi = run_query(engine, "SELECT COUNT(*) AS n FROM flights_clean")["n"][0]
    exported = int(pd.read_csv(PROCESSED_DIR / "kpi_airline_month.csv")["total_flights"].sum())
    status = "OK" if kpi == exported else "MISMATCH"
    print(f"  check: flights in kpi_airline_month.csv = {exported:,} vs database = {kpi:,}  {status}")


if __name__ == "__main__":
    main()
