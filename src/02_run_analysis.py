"""
02_run_analysis.py

Step 2 of the pipeline. Runs every analysis SQL file (03 to 09) in order.
Each file contains several queries, each starting with a '-- name: xxx' line.
The result of every query is saved to outputs/tables/xxx.csv, and a short
preview is printed so you can see the numbers as they are produced.
"""

import time

import pandas as pd

from db import SQL_DIR, TABLES_DIR, get_engine, run_query, split_named_queries

ANALYSIS_FILES = [
    "03_overview.sql",
    "04_cause_breakdown.sql",
    "05_airline_analysis.sql",
    "06_airport_analysis.sql",
    "07_time_patterns.sql",
    "08_late_aircraft_chain.sql",
    "09_cancellations.sql",
]


def main():
    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    engine = get_engine()
    pd.set_option("display.width", 200)
    pd.set_option("display.max_columns", 20)

    for file_name in ANALYSIS_FILES:
        print(f"\n=== {file_name} ===")
        sql_text = (SQL_DIR / file_name).read_text()
        for name, sql in split_named_queries(sql_text):
            t0 = time.time()
            df = run_query(engine, sql)
            df.to_csv(TABLES_DIR / f"{name}.csv", index=False)
            print(f"\n-- {name}  ({len(df)} rows, {time.time() - t0:.1f}s) -> outputs/tables/{name}.csv")
            print(df.head(8).to_string(index=False))

    print("\nAll analysis tables saved to outputs/tables/")


if __name__ == "__main__":
    main()
