import sqlite3

from config import Config


# LIVE DB 필수 테이블
REQUIRED_TABLES = {
    "readings",
    "system_status",
    "incidents",
    "request_logs",
    "response_actions"
}


# 01. LIVE DB 준비 상태 확인
def check_database_ready():

    conn = None

    try:

        # DB 파일 존재 여부 확인
        if not Config.LIVE_DB_PATH.is_file():
            return False

        # 읽기 전용 DB 연결
        db_uri = Config.LIVE_DB_PATH.resolve().as_uri()

        conn = sqlite3.connect(
            f"{db_uri}?mode=ro",
            uri=True,
            timeout=2.0
        )

        # 기본 SQL 실행 확인
        conn.execute("SELECT 1").fetchone()

        # 필수 테이블 존재 여부 확인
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
            conn.close()