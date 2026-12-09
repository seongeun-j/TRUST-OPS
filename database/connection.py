import sqlite3
from pathlib import Path
from config import Config
from contextlib import contextmanager


def get_connection(db_path=None):

    # 1. 데이터베이스 경로 설정
    if db_path is None:
        db_path = Config.LIVE_DB_PATH

    db_path = Path(db_path)

    # 2. 데이터베이스 저장 폴더 확인
    db_path.parent.mkdir(parents=True, exist_ok=True)

    # 3. SQLite 연결
    conn = sqlite3.connect(
        str(db_path),
        timeout=5.0
    )

    # 4. 컬럼 이름으로 데이터 접근
    conn.row_factory = sqlite3.Row

    # 5. 외래키 제약조건 활성화
    conn.execute("PRAGMA foreign_keys = ON")

    return conn

# 02. 트랜잭션 관리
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