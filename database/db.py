# database/db.py
# Handles the connection between the Flask backend and the SQL database.
# Provides reusable database connection functionality so routes and
# services do not need to repeat database connection code.

import os
import pyodbc
from contextlib import contextmanager
from datetime import datetime
from decimal import Decimal

def _odbc_value(value):
    return "{" + value.replace("}", "}}") + "}"

def get_db_connection():
    """
    Establish a connection to the SQL database.
    Returns a database connection object.
    """
    server = os.getenv("SQL_SERVER_NAME", "").strip()
    database = os.getenv("SQL_DATABASE_NAME", "").strip()
    username = os.getenv("SQL_USERNAME", "").strip()
    password = os.getenv("SQL_PASSWORD", "")
    driver = os.getenv("DRIVER", "ODBC Driver 17 for SQL Server").strip("{} ")
    if not all((server, database, username, password)):
        raise RuntimeError("SQL database environment variables are not fully configured")

    connection_string = (
        f"DRIVER={{{driver}}};"
        f"SERVER={server};PORT=1433;"
        f"DATABASE={database};UID={username};PWD={password}"
    )

    return pyodbc.connect(connection_string)

@contextmanager
def db_cursor(commit=False, connection_factory=None):
    """
    Open a connection and cursor, yield the cursor, then clean up.
    When commit is True the transaction is committed if the block succeeds;
    closing a connection without committing rolls the transaction back.
    """
    conn = (connection_factory or get_db_connection)()
    cursor = conn.cursor()
    try:
        yield cursor
        if commit:
            conn.commit()
    finally:
        cursor.close()
        conn.close()


def _json_value(value):
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime):
        # Timestamps are written with SYSUTCDATETIME(), so naive values are UTC.
        if value.tzinfo is None:
            return value.isoformat() + "Z"
        return value.isoformat()
    return value


def row_to_dict(cursor, row):
    """Convert a pyodbc row into a JSON-friendly dict keyed by column name."""
    if row is None:
        return None
    columns = [column[0] for column in cursor.description]
    return {column: _json_value(value) for column, value in zip(columns, row)}


def rows_to_dicts(cursor, rows):
    columns = [column[0] for column in cursor.description]
    return [{column: _json_value(value) for column, value in zip(columns, row)} for row in rows]
