import sqlite3

from app import create_app
from config import Config
from database.initialize import initialize_database


# 07. 정상 데이터베이스 상태 확인
def test_health_ready(tmp_path, monkeypatch):

    db_path = tmp_path / "healthy.db"

    monkeypatch.setattr(
        Config,
        "LIVE_DB_PATH",
        db_path
    )

    initialize_database(db_path)

    client = create_app().test_client()

    response = client.get("/health/ready")

    assert response.status_code == 200

    assert response.get_json() == {
        "status": "READY",
        "database": "UP"
    }


# 08. 데이터베이스 파일 미존재
def test_health_missing_database(tmp_path, monkeypatch):

    db_path = tmp_path / "missing.db"

    monkeypatch.setattr(
        Config,
        "LIVE_DB_PATH",
        db_path
    )

    client = create_app().test_client()

    response = client.get("/health/ready")

    assert response.status_code == 503

    assert response.get_json() == {
        "status": "NOT_READY",
        "database": "DOWN"
    }

    # 상태 점검 과정에서 DB가 생성되지 않아야 함
    assert not db_path.exists()

    # 애플리케이션 자체는 정상 실행 중
    assert client.get("/health/live").status_code == 200


# 09. 필수 테이블 누락
def test_health_missing_tables(tmp_path, monkeypatch):

    db_path = tmp_path / "incomplete.db"

    monkeypatch.setattr(
        Config,
        "LIVE_DB_PATH",
        db_path
    )

    conn = sqlite3.connect(db_path)

    try:

        conn.execute("""
            CREATE TABLE readings (
                reading_id INTEGER PRIMARY KEY
            )
        """)

        conn.commit()

    finally:

        conn.close()

    client = create_app().test_client()

    response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.get_json()["status"] == "NOT_READY"


# 10. 손상된 데이터베이스 파일
def test_health_corrupted_database(tmp_path, monkeypatch):

    db_path = tmp_path / "corrupted.db"

    monkeypatch.setattr(
        Config,
        "LIVE_DB_PATH",
        db_path
    )

    # 정상 SQLite 파일이 아닌 합성 데이터 생성
    db_path.write_bytes(b"Invalid SQLite Database")

    client = create_app().test_client()

    response = client.get("/health/ready")

    assert response.status_code == 503

    assert response.get_json() == {
        "status": "NOT_READY",
        "database": "DOWN"
    }