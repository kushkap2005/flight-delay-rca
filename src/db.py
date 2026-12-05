"""
db.py - small helper shared by all scripts in src/.

It does three things:
  1. Reads the database settings from the .env file (never hardcoded).
  2. Creates a SQLAlchemy engine (a reusable connection factory).
  3. Runs a SQL query and returns the result as a pandas DataFrame.
"""

import os
from decimal import Decimal
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import URL

# Project folders, worked out from where this file lives (src/db.py)
PROJECT_ROOT = Path(__file__).resolve().parent.parent
SQL_DIR = PROJECT_ROOT / "sql"
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
TABLES_DIR = PROJECT_ROOT / "outputs" / "tables"
CHARTS_DIR = PROJECT_ROOT / "outputs" / "charts"
DECK_DIR = PROJECT_ROOT / "outputs" / "deck"

# Load DB_HOST, DB_PORT, ... from .env into environment variables
load_dotenv(PROJECT_ROOT / ".env")


def get_db_settings():
    """Return the connection settings from .env as a dictionary."""
    return {
        "host": os.getenv("DB_HOST", "localhost"),
        "port": int(os.getenv("DB_PORT", "5432")),
        "database": os.getenv("DB_NAME", "flight_rca"),
        "username": os.getenv("DB_USER"),
        "password": os.getenv("DB_PASSWORD") or None,  # empty password -> None
    }


def get_engine(database=None):
    """
    Create a SQLAlchemy engine for the project database.
    Pass database="postgres" to connect to the default database instead
    (needed once, to create the project database).
    """
    settings = get_db_settings()
    if database is not None:
        settings["database"] = database
    url = URL.create(drivername="postgresql+psycopg2", **settings)
    return create_engine(url)


def run_query(engine, sql):
    """
    Run one SELECT query and return a pandas DataFrame.

    We use the raw psycopg2 cursor instead of pandas.read_sql because our SQL
    files contain comments with characters like ':' that SQLAlchemy would
    otherwise try to treat as query parameters.
    """
    connection = engine.raw_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(sql)
        columns = [col[0] for col in cursor.description]
        rows = cursor.fetchall()
        cursor.close()
    finally:
        connection.close()

    df = pd.DataFrame(rows, columns=columns)

    # PostgreSQL NUMERIC values arrive as Python Decimal objects.
    # Convert those columns to normal floats so pandas can do maths on them.
    for col in df.columns:
        if df[col].map(lambda v: isinstance(v, Decimal)).any():
            df[col] = df[col].astype(float)
    return df


def run_sql_script(engine, sql):
    """Run SQL that returns nothing (CREATE, DROP, ...). Commits at the end."""
    connection = engine.raw_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(sql)
        connection.commit()
        cursor.close()
    finally:
        connection.close()


def split_named_queries(sql_text):
    """
    Split a SQL file into separate queries using the '-- name: xxx' markers.
    Returns a list of (name, sql) pairs. Text before the first marker
    (the file's header comment) is ignored.
    """
    queries = []
    current_name = None
    current_lines = []
    for line in sql_text.splitlines():
        if line.strip().startswith("-- name:"):
            if current_name is not None:
                queries.append((current_name, "\n".join(current_lines).strip()))
            current_name = line.split("-- name:")[1].strip()
            current_lines = []
        elif current_name is not None:
            current_lines.append(line)
    if current_name is not None:
        queries.append((current_name, "\n".join(current_lines).strip()))
    return queries
