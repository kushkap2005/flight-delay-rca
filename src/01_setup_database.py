"""
01_setup_database.py

Step 1 of the pipeline. It:
  1. Creates the PostgreSQL database (flight_rca) if it does not exist yet.
  2. Creates the raw tables       (sql/01_create_tables.sql).
  3. Loads the three CSV files with PostgreSQL COPY.
  4. Builds the clean views       (sql/02_clean_views.sql).
  5. Prints row counts and checks them against the CSV files.

Why COPY? flights.csv has about 5.8 million rows (~590 MB). COPY streams the
file straight into PostgreSQL in one fast operation, so we never hold all
rows in Python memory (which pandas.read_csv + to_sql would do, slowly).
"""

import time

from db import RAW_DIR, SQL_DIR, get_db_settings, get_engine, run_query, run_sql_script

# CSV file -> table it goes into
CSV_TO_TABLE = {
    "airlines.csv": "airlines",
    "airports.csv": "airports",
    "flights.csv": "flights",
}


def create_database_if_missing():
    """Connect to the default 'postgres' database and create flight_rca if needed."""
    db_name = get_db_settings()["database"]
    engine = get_engine(database="postgres")
    connection = engine.raw_connection().driver_connection  # the plain psycopg2 connection
    try:
        # CREATE DATABASE cannot run inside a transaction, so switch on autocommit
        connection.autocommit = True
        cursor = connection.cursor()
        cursor.execute("SELECT 1 FROM pg_database WHERE datname = %s", (db_name,))
        if cursor.fetchone() is None:
            cursor.execute(f'CREATE DATABASE "{db_name}"')
            print(f"Created database '{db_name}'.")
        else:
            print(f"Database '{db_name}' already exists.")
        cursor.close()
    finally:
        connection.close()
    engine.dispose()


def count_csv_rows(path):
    """Count data rows in a CSV (all lines minus the header), reading line by line."""
    with open(path, "r", encoding="utf-8") as f:
        return sum(1 for _ in f) - 1


def load_csv_with_copy(engine, csv_path, table_name):
    """Stream one CSV file into a table using PostgreSQL COPY."""
    copy_sql = f"COPY {table_name} FROM STDIN WITH (FORMAT csv, HEADER true)"
    connection = engine.raw_connection()
    try:
        cursor = connection.cursor()
        with open(csv_path, "r", encoding="utf-8") as f:
            # copy_expert reads the file in chunks and sends it to PostgreSQL;
            # empty fields in the CSV become NULL.
            cursor.copy_expert(copy_sql, f)
        connection.commit()
        cursor.close()
    finally:
        connection.close()


def main():
    start = time.time()

    print("Step 1/5: create database")
    create_database_if_missing()
    engine = get_engine()

    print("Step 2/5: create raw tables (sql/01_create_tables.sql)")
    run_sql_script(engine, (SQL_DIR / "01_create_tables.sql").read_text())

    print("Step 3/5: load CSV files with COPY")
    for csv_name, table_name in CSV_TO_TABLE.items():
        t0 = time.time()
        load_csv_with_copy(engine, RAW_DIR / csv_name, table_name)
        print(f"  loaded {csv_name:<13} -> {table_name:<9} in {time.time() - t0:5.1f}s")

    print("Step 4/5: build clean views (sql/02_clean_views.sql)")
    t0 = time.time()
    run_sql_script(engine, (SQL_DIR / "02_clean_views.sql").read_text())
    print(f"  built flights_clean and flights_valid_airports in {time.time() - t0:.1f}s")

    print("Step 5/5: check row counts (CSV rows vs table rows)")
    all_match = True
    for csv_name, table_name in CSV_TO_TABLE.items():
        csv_rows = count_csv_rows(RAW_DIR / csv_name)
        table_rows = int(run_query(engine, f"SELECT COUNT(*) AS n FROM {table_name}")["n"][0])
        status = "OK" if csv_rows == table_rows else "MISMATCH"
        all_match = all_match and csv_rows == table_rows
        print(f"  {table_name:<9} csv={csv_rows:>10,}  table={table_rows:>10,}  {status}")

    clean_rows = int(run_query(engine, "SELECT COUNT(*) AS n FROM flights_clean")["n"][0])
    print(f"  flights_clean view rows = {clean_rows:,}")

    if not all_match:
        raise SystemExit("Row counts do not match - check the load before continuing.")
    print(f"Database setup finished in {time.time() - start:.0f}s.")


if __name__ == "__main__":
    main()
