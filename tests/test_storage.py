import sqlite3
from pathlib import Path

from database.repository import (
    insert_reading,
    upsert_reading,
    get_latest_reading,
    get_reading_by_date,
    get_reading_history,
    count_readings
)

import pytest

from database.connection import get_connection, transaction
from database.initialize import initialize_database

from config import Config

from database.lab_storage import (
    create_lab_id,
    get_lab_db_path,
    initialize_lab_database
)

def test_insert_and_read():

    # 1. 임시 데이터베이스 연결
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")

    try:

        # 2. 테이블 생성
        schema_path = (
            Path(__file__).resolve().parents[1]
            / "database"
            / "schema.sql"
        )

        conn.executescript(
            schema_path.read_text(encoding="utf-8")
        )

        # 3. 합성 테스트 데이터
        reading = {
            "signal_id": "test-signal",
            "record_date": "2026-08-24",
            "normalized_value": 100,
            "unit": "pt",
            "source_name": "Synthetic Test",
            "source_url": "https://example.invalid/test",
            "source_time": None,
            "fetched_at": "2026-08-24T00:00:00Z",
            "record_timezone": "Asia/Seoul"
        }

        # 4. 데이터 저장
        reading_id = insert_reading(conn, reading)
        conn.commit()

        # 5. 데이터 조회
        latest = get_latest_reading(conn, "test-signal")

        by_date = get_reading_by_date(
            conn,
            "test-signal",
            "2026-08-24"
        )

        history = get_reading_history(conn, "test-signal")

        # 6. 결과 검증
        assert reading_id == 1
        assert latest["normalized_value"] == 100
        assert latest["reading_id"] == reading_id
        assert latest["source_time"] is None
        assert latest["first_fetched_at"] == reading["fetched_at"]
        assert by_date == latest
        assert history == [latest]
        assert count_readings(conn, "test-signal") == 1

    finally:

        conn.close()
        
def test_upsert_reading():

    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")

    try:

        schema_path = (
            Path(__file__).resolve().parents[1]
            / "database"
            / "schema.sql"
        )

        conn.executescript(
            schema_path.read_text(encoding="utf-8")
        )

        # 1. 첫 번째 날짜 최초 수집
        reading = {
            "signal_id": "test-signal",
            "record_date": "2026-08-24",
            "normalized_value": 100,
            "unit": "pt",
            "source_name": "Synthetic Test",
            "source_url": "https://example.invalid/test",
            "source_time": None,
            "fetched_at": "2026-08-24T00:00:00Z",
            "record_timezone": "Asia/Seoul"
        }

        first_id = upsert_reading(conn, reading)

        assert count_readings(conn, "test-signal") == 1

        # 2. 동일 날짜 재수집
        updated_reading = {
            **reading,
            "normalized_value": 105,
            "fetched_at": "2026-08-24T09:00:00Z"
        }

        updated_id = upsert_reading(
            conn,
            updated_reading
        )

        latest = get_latest_reading(conn, "test-signal")

        assert first_id == updated_id
        assert count_readings(conn, "test-signal") == 1
        assert latest["normalized_value"] == 105

        assert latest["first_fetched_at"] == (
            reading["fetched_at"]
        )

        assert latest["fetched_at"] == (
            updated_reading["fetched_at"]
        )

        # 3. 다음 날짜 신규 수집
        next_reading = {
            **reading,
            "record_date": "2026-08-25",
            "normalized_value": 120,
            "fetched_at": "2026-08-25T00:00:00Z"
        }

        next_id = upsert_reading(conn, next_reading)

        conn.commit()

        history = get_reading_history(
            conn,
            "test-signal"
        )

        # 4. 최종 결과 검증
        assert next_id != first_id
        assert count_readings(conn, "test-signal") == 2

        assert history[0]["normalized_value"] == 105
        assert history[1]["normalized_value"] == 120

    finally:

        conn.close()
        
# 03. 트랜잭션 정상 저장 테스트
def test_transaction_commit(tmp_path):

    db_path = tmp_path / "test_commit.db"

    initialize_database(db_path)

    reading = {
        "signal_id": "test-signal",
        "record_date": "2026-08-24",
        "normalized_value": 100,
        "unit": "pt",
        "source_name": "Synthetic Test",
        "source_url": "https://example.invalid/test",
        "source_time": None,
        "fetched_at": "2026-08-24T00:00:00Z",
        "record_timezone": "Asia/Seoul"
    }

    # 정상 트랜잭션 실행
    with transaction(db_path) as conn:

        upsert_reading(conn, reading)

    # 새로운 연결에서 저장 여부 확인
    conn = get_connection(db_path)

    try:

        assert count_readings(conn, "test-signal") == 1

        latest = get_latest_reading(conn, "test-signal")

        assert latest["normalized_value"] == 100

    finally:

        conn.close()


# 04. 트랜잭션 롤백 테스트
def test_transaction_rollback(tmp_path):

    db_path = tmp_path / "test_rollback.db"

    initialize_database(db_path)

    reading = {
        "signal_id": "test-signal",
        "record_date": "2026-08-24",
        "normalized_value": 100,
        "unit": "pt",
        "source_name": "Synthetic Test",
        "source_url": "https://example.invalid/test",
        "source_time": None,
        "fetched_at": "2026-08-24T00:00:00Z",
        "record_timezone": "Asia/Seoul"
    }

    # 기존 정상 데이터 저장
    with transaction(db_path) as conn:

        upsert_reading(conn, reading)

    # 새로운 데이터 준비
    updated_reading = {
        **reading,
        "normalized_value": 999,
        "fetched_at": "2026-08-24T09:00:00Z"
    }

    # 의도적으로 장애 발생
    with pytest.raises(RuntimeError):

        with transaction(db_path) as conn:

            upsert_reading(conn, updated_reading)

            raise RuntimeError("Simulated transaction failure")

    # 롤백 이후 기존 데이터 보호 여부 확인
    conn = get_connection(db_path)

    try:

        latest = get_latest_reading(conn, "test-signal")

        assert latest["normalized_value"] == 100

        assert latest["fetched_at"] == reading["fetched_at"]

        assert count_readings(conn, "test-signal") == 1

    finally:

        conn.close()
        

# 05. LIVE 및 LAB 데이터베이스 분리 테스트
def test_lab_database_isolation(tmp_path, monkeypatch):

    monkeypatch.setattr(
        Config,
        "LAB_DIR",
        tmp_path / "labs"
    )

    live_path = tmp_path / "live.db"

    initialize_database(live_path)

    # 서로 다른 LAB 생성
    lab_a = create_lab_id()
    lab_b = create_lab_id()

    lab_a_path = initialize_lab_database(lab_a)
    lab_b_path = initialize_lab_database(lab_b)

    assert lab_a != lab_b
    assert lab_a_path != lab_b_path

    reading = {
        "signal_id": "test-signal",
        "record_date": "2026-08-24",
        "normalized_value": 100,
        "unit": "pt",
        "source_name": "Synthetic Test",
        "source_url": "https://example.invalid/test",
        "source_time": None,
        "fetched_at": "2026-08-24T00:00:00Z",
        "record_timezone": "Asia/Seoul"
    }

    # LAB A에만 데이터 저장
    with transaction(lab_a_path) as conn:

        upsert_reading(conn, reading)

    # 각 DB의 독립성 검증
    for db_path, expected_count in [
        (live_path, 0),
        (lab_a_path, 1),
        (lab_b_path, 0)
    ]:

        conn = get_connection(db_path)

        try:

            assert count_readings(
                conn,
                "test-signal"
            ) == expected_count

            tables = {
                row[1]
                for row in conn.execute("PRAGMA table_list")
                if not row[1].startswith("sqlite_")
            }

            if db_path == live_path:

                assert len(tables) == 5
                assert "test_results" not in tables

            else:

                assert len(tables) == 6
                assert "test_results" in tables

        finally:

            conn.close()


# 06. 비정상 LAB 경로 접근 차단 테스트
def test_invalid_lab_id():

    invalid_ids = [
        "../live",
        "../../config",
        "live.db",
        "",
        None
    ]

    for lab_id in invalid_ids:

        with pytest.raises(ValueError):

            get_lab_db_path(lab_id)
            
# 11. SQL Injection 방어 테스트
def test_sql_injection_protection(tmp_path):

    db_path = tmp_path / "test_security.db"

    initialize_database(db_path)

    reading = {
        "signal_id": "test-signal",
        "record_date": "2026-08-24",
        "normalized_value": 100,
        "unit": "pt",
        "source_name": "Synthetic Test",
        "source_url": "https://example.invalid/test",
        "source_time": None,
        "fetched_at": "2026-08-24T00:00:00Z",
        "record_timezone": "Asia/Seoul"
    }

    with transaction(db_path) as conn:

        upsert_reading(conn, reading)

    conn = get_connection(db_path)

    try:

        # 비정상 SQL 입력
        invalid_input = "' OR '1'='1' --"

        result = get_latest_reading(
            conn,
            invalid_input
        )

        # 비정상 입력으로 정상 데이터가 조회되면 안 됨
        assert result is None

        assert get_reading_history(
            conn,
            invalid_input
        ) == []

        # 기존 정상 데이터 보호 확인
        assert count_readings(conn, "test-signal") == 1

        assert get_latest_reading(
            conn,
            "test-signal"
        )["normalized_value"] == 100

    finally:

        conn.close()

# 12. 외래키 제약조건 테스트
def test_foreign_key_constraint(tmp_path):

    db_path = tmp_path / "test_foreign_key.db"

    initialize_database(db_path)

    conn = get_connection(db_path)

    try:

        # 외래키 검증 활성화 확인
        assert conn.execute(
            "PRAGMA foreign_keys"
        ).fetchone()[0] == 1

        # 존재하지 않는 장애 번호 참조
        with pytest.raises(sqlite3.IntegrityError):

            conn.execute(
                """
                INSERT INTO response_actions (
                    incident_id,
                    action_type,
                    action_result,
                    executed_at,
                    description
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    999,
                    "DETECT",
                    "SUCCESS",
                    "2026-08-24T00:00:00Z",
                    "Foreign key test"
                )
            )

        conn.rollback()

        # 잘못된 데이터가 저장되지 않았는지 확인
        count = conn.execute(
            "SELECT COUNT(*) FROM response_actions"
        ).fetchone()[0]

        assert count == 0

    finally:

        conn.close()
        
# 13. 동일 장애 중복 생성 방지 테스트
def test_duplicate_open_incident(tmp_path):

    db_path = tmp_path / "test_incident.db"

    initialize_database(db_path)

    conn = get_connection(db_path)

    sql = """
        INSERT INTO incidents (
            signal_id,
            error_code,
            failure_layer,
            severity,
            status,
            detected_at,
            description
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """

    incident = (
        "test-signal",
        "timeout",
        "NETWORK",
        "MEDIUM",
        "OPEN",
        "2026-08-24T00:00:00Z",
        "Synthetic timeout incident"
    )

    try:

        # 최초 장애 등록
        conn.execute(sql, incident)
        conn.commit()

        # 동일한 미해결 장애 중복 등록 시도
        with pytest.raises(sqlite3.IntegrityError):

            conn.execute(sql, incident)

        conn.rollback()

        # 기존 장애가 한 건만 유지되는지 확인
        count = conn.execute(
            "SELECT COUNT(*) FROM incidents"
        ).fetchone()[0]

        assert count == 1

        # 기존 장애 복구 처리
        conn.execute(
            """
            UPDATE incidents
            SET status = ?,
                recovered_at = ?
            WHERE signal_id = ?
              AND error_code = ?
              AND status = ?
            """,
            (
                "RESOLVED",
                "2026-08-24T00:05:00Z",
                "test-signal",
                "timeout",
                "OPEN"
            )
        )

        conn.commit()

        # 복구 이후 동일 유형의 신규 장애 등록
        new_incident = (
            "test-signal",
            "timeout",
            "NETWORK",
            "MEDIUM",
            "OPEN",
            "2026-08-24T00:10:00Z",
            "New timeout incident"
        )

        conn.execute(sql, new_incident)
        conn.commit()

        # 전체 장애 기록은 두 건
        assert conn.execute(
            "SELECT COUNT(*) FROM incidents"
        ).fetchone()[0] == 2

        # 현재 미해결 장애는 한 건
        assert conn.execute(
            """
            SELECT COUNT(*)
            FROM incidents
            WHERE status = ?
            """,
            ("OPEN",)
        ).fetchone()[0] == 1

    finally:

        conn.close()