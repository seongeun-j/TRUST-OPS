import sqlite3
from pathlib import Path
from contextlib import contextmanager

from config import Config


def uses_cloud_database(db_path=None):

    if Config.DB_BACKEND not in {"sqlite", "turso"}:
        raise sqlite3.OperationalError(
            "Unsupported database backend"
        )

    if Config.DB_BACKEND != "turso":
        return False

    if db_path is None:
        return True

    return (
        Path(db_path).resolve()
        == Config.LIVE_DB_PATH.resolve()
    )


def get_connection(db_path=None):

    # 1. 운영 LIVE 원격 DB 연결
    if uses_cloud_database(db_path):

        from database.cloud_connection import CloudConnection

        return CloudConnection()

    # 2. 로컬 SQLite 경로 설정
    if db_path is None:
        db_path = Config.LIVE_DB_PATH

    db_path = Path(db_path)

    # 3. 데이터베이스 폴더 확인
    db_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    # 4. SQLite 연결
    conn = sqlite3.connect(
        str(db_path),
        timeout=5.0
    )

    # 5. 컬럼 이름으로 데이터 접근
    conn.row_factory = sqlite3.Row

    # 6. 외래키 제약조건 활성화
    conn.execute("PRAGMA foreign_keys = ON")

    return conn


@contextmanager
def transaction(db_path=None, *, immediate=False):

    conn = get_connection(db_path)

    try:

        conn.execute(
            "BEGIN IMMEDIATE" if immediate else "BEGIN"
        )

        yield conn

        conn.commit()

    except BaseException:

        conn.rollback()

        raise

    finally:

        conn.close()