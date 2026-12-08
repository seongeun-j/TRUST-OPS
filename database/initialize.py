from pathlib import Path
from config import Config
from database.connection import get_connection


# 1. SQL 파일 경로 설정
SCHEMA_DIR = Path(__file__).resolve().parent

COMMON_SCHEMA = SCHEMA_DIR / "schema.sql"
LAB_SCHEMA = SCHEMA_DIR / "lab_schema.sql"


# 2. 공통 데이터베이스 초기화
def initialize_database(db_path, is_lab=False):

    conn = get_connection(db_path)

    try:

        # 공통 테이블 생성
        common_sql = COMMON_SCHEMA.read_text(encoding="utf-8")
        conn.executescript(common_sql)

        # LAB 전용 테이블 생성
        if is_lab:
            lab_sql = LAB_SCHEMA.read_text(encoding="utf-8")
            conn.executescript(lab_sql)

        conn.commit()

    finally:
        conn.close()


# 3. LIVE 데이터베이스 초기화
def initialize_live_database():

    initialize_database(
        db_path=Config.LIVE_DB_PATH,
        is_lab=False
    )


# 4. 직접 실행 시 LIVE DB 초기화
if __name__ == "__main__":

    initialize_live_database()

    print("TRUST OPS - Database Initialization")
    print("LIVE DATABASE: SUCCESS")
    print(f"DB PATH: {Config.LIVE_DB_PATH}")