import sqlite3

from config import Config
from database.connection import (
    get_connection,
    uses_cloud_database
)


REQUIRED_TABLES = {
    "readings",
    "system_status",
    "incidents",
    "request_logs",
    "response_actions"
}


def check_database_ready():

    conn = None

    try:

        if uses_cloud_database():

            conn = get_connection()

            conn.execute("SELECT 1").fetchone()

            tables = {
                row[0]
                for row in conn.execute("""
                    SELECT name
                    FROM sqlite_master
                    WHERE type = 'table'
                """)
            }

        else:

            if not Config.LIVE_DB_PATH.is_file():
                return False

            db_uri = Config.LIVE_DB_PATH.resolve().as_uri()

            conn = sqlite3.connect(
                f"{db_uri}?mode=ro",
                uri=True,
                timeout=2.0
            )

            conn.execute("SELECT 1").fetchone()

            tables = {
                row[1]
                for row in conn.execute("PRAGMA table_list")
                if row[2] == "table"
            }

        return REQUIRED_TABLES.issubset(tables)

    except (sqlite3.Error, OSError):

        return False

    finally:

        if conn is not None:

            try:
                conn.close()
            except (sqlite3.Error, OSError):
                pass