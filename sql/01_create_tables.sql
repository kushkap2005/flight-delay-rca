-- =====================================================================
-- 01_create_tables.sql
-- Creates the three raw tables that hold the CSV files exactly as they
-- arrive. No cleaning happens here; cleaning is done in 02_clean_views.sql.
--
-- Run by: src/01_setup_database.py (before loading the CSVs with COPY)
-- =====================================================================

-- Drop old copies so the script can be re-run safely.
-- CASCADE also drops the views built on top of these tables.
DROP TABLE IF EXISTS flights  CASCADE;
DROP TABLE IF EXISTS airlines CASCADE;
DROP TABLE IF EXISTS airports CASCADE;


-- Lookup table: 2-letter airline code -> airline name (14 rows)
CREATE TABLE airlines (
    iata_code  VARCHAR(2) PRIMARY KEY,
    airline    TEXT NOT NULL
);


-- Lookup table: 3-letter airport code -> airport details (322 rows)
-- Latitude/longitude are blank for 3 airports in the source file, so they
-- are allowed to be NULL.
CREATE TABLE airports (
    iata_code  VARCHAR(3) PRIMARY KEY,
    airport    TEXT,
    city       TEXT,
    state      VARCHAR(2),
    country    TEXT,
    latitude   NUMERIC(9, 5),
    longitude  NUMERIC(9, 5)
);


-- Fact table: one row per scheduled flight in 2015 (about 5.8 million rows).
-- Column order matches flights.csv exactly, which COPY needs.
--
-- Notes:
--   * Times such as scheduled_departure are stored as HHMM integers,
--     e.g. 5 = 00:05 and 1430 = 14:30. Dividing by 100 gives the hour.
--   * origin_airport / destination_airport are VARCHAR(5), not VARCHAR(3),
--     because October 2015 uses 5-digit numeric airport IDs (see 03_overview.sql).
--   * The five *_delay cause columns are only filled for some flights,
--     so they are nullable.
CREATE TABLE flights (
    year                 INTEGER,
    month                INTEGER,
    day                  INTEGER,
    day_of_week          INTEGER,      -- 1 = Monday ... 7 = Sunday
    airline              VARCHAR(2),
    flight_number        INTEGER,
    tail_number          VARCHAR(10),  -- identifies the physical aircraft
    origin_airport       VARCHAR(5),
    destination_airport  VARCHAR(5),
    scheduled_departure  INTEGER,      -- HHMM
    departure_time       INTEGER,      -- HHMM
    departure_delay      INTEGER,      -- minutes (negative = left early)
    taxi_out             INTEGER,
    wheels_off           INTEGER,
    scheduled_time       INTEGER,
    elapsed_time         INTEGER,
    air_time             INTEGER,
    distance             INTEGER,      -- miles
    wheels_on            INTEGER,
    taxi_in              INTEGER,
    scheduled_arrival    INTEGER,      -- HHMM
    arrival_time         INTEGER,      -- HHMM
    arrival_delay        INTEGER,      -- minutes (negative = arrived early)
    diverted             INTEGER,      -- 1 = diverted to another airport
    cancelled            INTEGER,      -- 1 = cancelled
    cancellation_reason  CHAR(1),      -- A=Airline, B=Weather, C=Air system, D=Security
    air_system_delay     INTEGER,      -- minutes caused by the air traffic / airport system
    security_delay       INTEGER,      -- minutes caused by security
    airline_delay        INTEGER,      -- minutes caused by the airline (crew, maintenance, fuelling...)
    late_aircraft_delay  INTEGER,      -- minutes caused by the aircraft arriving late from its previous flight
    weather_delay        INTEGER       -- minutes caused by severe weather
);
