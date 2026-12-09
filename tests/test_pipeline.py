import json
from requests import Response
from config import Config

import sqlite3
import pytest

from unittest.mock import patch
from database.repository import get_latest_reading
from services.pipeline import run_live_pipeline

from database.initialize import initialize_database
from database.connection import get_connection
from database.repository import count_readings
from services.storage import save_validated_reading


def make_reading(
    value=100,
    fetched_at="2026-12-09T00:00:00+00:00",
    record_date="2026-12-09",
):
    return {
        "signal_id": "test-signal",
        "normalized_value": value,
        "unit": "건",
        "source_name": "Synthetic Test",
        "source_url": "https://example.com/test",
        "source_time": None,
        "fetched_at": fetched_at,
        "record_timezone": "Asia/Seoul",
        "record_date": record_date,
    }

def make_collection(
    error_code="none",
    completed_at="2026-12-09T00:00:00+00:00",
):
    """
    테스트 전용 API 요청 메타데이터 생성
    """

    http_status_map = {
        "none": 200,
        "timeout": None,
        "auth": 401,
        "rate_limit": 429,
        "offline": None,
        "schema_error": 200,
    }

    from datetime import datetime, timedelta

    completed = datetime.fromisoformat(
        completed_at
    )

    requested = completed - timedelta(
        milliseconds=150
    )

    return {
        "requested_at": requested.isoformat(),
        "completed_at": completed.isoformat(),
        "http_status": http_status_map[error_code],
        "response_ms": 150.0,
    }

def test_same_date_upsert(tmp_path):

    # 1. 임시 테스트 DB 생성
    db_path = tmp_path / "test_pipeline.db"
    initialize_database(db_path)

    # 2. 최초 데이터 저장
    first = save_validated_reading(
        make_reading(value=100),
        db_path=db_path,
    )

    # 3. 동일 날짜의 새로운 데이터 저장
    second = save_validated_reading(
        make_reading(
            value=105,
            fetched_at="2026-12-09T01:00:00+00:00",
        ),
        db_path=db_path,
    )

    # 4. 저장 방식 검증
    assert first["success"] is True
    assert second["success"] is True

    assert first["operation"] == "INSERT"
    assert second["operation"] == "UPDATE"

    # 5. 동일 레코드 유지 검증
    assert first["reading_id"] == second["reading_id"]

    # 6. 데이터 갱신 검증
    assert first["reading"]["normalized_value"] == 100
    assert second["reading"]["normalized_value"] == 105

    # 7. 최초 수집 시간 유지 검증
    assert (
        first["reading"]["first_fetched_at"]
        == second["reading"]["first_fetched_at"]
    )

    # 8. 최신 수집 시간 갱신 검증
    assert (
        second["reading"]["fetched_at"]
        == "2026-12-09T01:00:00+00:00"
    )

    # 9. 중복 레코드 생성 여부 검증
    conn = get_connection(db_path)

    try:
        assert count_readings(conn, "test-signal") == 1
    finally:
        conn.close()
        
def test_next_date_insert(tmp_path):

    db_path = tmp_path / "test_pipeline.db"
    initialize_database(db_path)

    # 1. 첫 번째 날짜 데이터 저장
    first = save_validated_reading(
        make_reading(value=100),
        db_path=db_path,
    )

    # 2. 다음 날짜 데이터 저장
    second = save_validated_reading(
        make_reading(
            value=120,
            fetched_at="2026-12-09T15:00:00+00:00",
            record_date="2026-12-10",
        ),
        db_path=db_path,
    )

    # 3. 저장 성공 여부 확인
    assert first["success"] is True
    assert second["success"] is True

    # 4. 두 데이터 모두 신규 저장인지 확인
    assert first["operation"] == "INSERT"
    assert second["operation"] == "INSERT"

    # 5. 서로 다른 레코드인지 확인
    assert first["reading_id"] != second["reading_id"]

    # 6. 기록 날짜 확인
    assert first["reading"]["record_date"] == "2026-12-09"
    assert second["reading"]["record_date"] == "2026-12-10"

    # 7. 기존 데이터 보존 및 신규 데이터 확인
    conn = get_connection(db_path)

    try:
        from database.repository import get_reading_by_date

        assert count_readings(conn, "test-signal") == 2

        previous = get_reading_by_date(
            conn, "test-signal", "2026-12-09"
        )

        current = get_reading_by_date(
            conn, "test-signal", "2026-12-10"
        )

        assert previous["normalized_value"] == 100
        assert current["normalized_value"] == 120

    finally:
        conn.close()
        
@pytest.mark.parametrize(
    "error_code, stage",
    [
        ("timeout", "collector"),
        ("auth", "collector"),
        ("rate_limit", "collector"),
        ("offline", "collector"),
        ("schema_error", "schema_validation"),
    ],
)
def test_preserve_last_good_reading(
    tmp_path,
    error_code,
    stage,
):

    # 1. 임시 테스트 DB 생성
    db_path = tmp_path / "test_pipeline.db"
    initialize_database(db_path)

    # 2. 정상 데이터 저장
    saved = save_validated_reading(
        make_reading(value=105),
        db_path=db_path,
    )

    original_reading = saved["reading"]

    # 3. 합성 장애 결과 구성
    failed_result = {
        "signal_id": "test-signal",
        "success": False,
        "stage": stage,
        "reading": None,
        "status": {
            "freshness": "stale",
            "error_code": error_code,
        },
        "error_code": error_code,
        "error_detail": "Synthetic failure test",
        "collection": make_collection(
            error_code=error_code,
        ),
    }

    # 4. 장애 상황 재현
    with patch(
        "services.pipeline.process_live_reading",
        return_value=failed_result,
    ):
        with patch(
            "services.operations_service.save_reading_in_transaction"
        ) as mock_save:

            result = run_live_pipeline(
                db_path=db_path
            )

            # 저장 함수가 호출되지 않았는지 확인
            mock_save.assert_not_called()

    # 5. 장애 처리 결과 검증
    assert result["success"] is False
    assert result["stage"] == stage
    assert result["error_code"] == error_code
    assert result["storage"] is None

    assert (
        result["processed"]["status"]["freshness"]
        == "stale"
    )

    # 6. 기존 정상 데이터 보존 확인
    conn = get_connection(db_path)

    try:
        latest = get_latest_reading(
            conn,
            "test-signal",
        )

        assert latest == original_reading
        assert latest["normalized_value"] == 105
        assert count_readings(
            conn, "test-signal"
        ) == 1

    finally:
        conn.close()
        
def make_successful_result(reading):

    return {
        "signal_id": reading["signal_id"],
        "success": True,
        "stage": "completed",
        "reading": reading,
        "status": {
            "freshness": "fresh",
            "error_code": "none",
        },
        "error_code": "none",
        "error_detail": None,
        "collection": make_collection(
            error_code="none",
            completed_at=reading["fetched_at"],
        ),
    }


# 1~3. DB 저장 장애 처리
@pytest.mark.parametrize(
    "error",
    [
        sqlite3.OperationalError("Unable to open database"),
        sqlite3.OperationalError("Database is locked"),
        PermissionError("Permission denied"),
    ],
)
def test_database_error_handling(tmp_path, error):

    db_path = tmp_path / "test_pipeline.db"
    initialize_database(db_path)

    processed = make_successful_result(
        make_reading(value=105)
    )

    with patch(
        "services.pipeline.process_live_reading",
        return_value=processed,
    ):
        with patch(
            "services.operations_service.save_reading_in_transaction",
            side_effect=error,
        ):
            result = run_live_pipeline(db_path)

    assert result["success"] is False
    assert result["stage"] == "storage"
    assert result["error_code"] == "db_error"
    assert result["storage"] is None

    # 데이터 검증 자체는 성공 상태 유지
    assert result["processed"]["success"] is True
    assert result["processed"]["error_code"] == "none"


# 4~5. 실제 SQL 실행 후 Rollback 검증
@pytest.mark.parametrize(
    "new_date",
    [
        False,
        True,
    ],
)
def test_storage_rollback(tmp_path, new_date):

    db_path = tmp_path / "test_pipeline.db"
    initialize_database(db_path)

    # 기존 정상 데이터 저장
    original = save_validated_reading(
        make_reading(value=105),
        db_path,
    )["reading"]

    # 저장할 신규 데이터 구성
    if new_date:
        incoming = make_reading(
            value=120,
            fetched_at="2026-12-10T00:00:00+00:00",
            record_date="2026-12-10",
        )
    else:
        incoming = make_reading(
            value=120,
            fetched_at="2026-12-09T01:00:00+00:00",
        )

    from database.repository import upsert_reading

    # 실제 SQL 실행 직후 강제로 오류 발생
    def write_then_fail(conn, reading):

        upsert_reading(conn, reading)

        raise sqlite3.OperationalError(
            "Synthetic failure after write"
        )

    processed = make_successful_result(incoming)

    with patch(
        "services.pipeline.process_live_reading",
        return_value=processed,
    ):
        with patch(
            "services.storage.upsert_reading",
            side_effect=write_then_fail,
        ):
            result = run_live_pipeline(db_path)

    # 저장 실패 결과 확인
    assert result["success"] is False
    assert result["stage"] == "storage"
    assert result["error_code"] == "db_error"
    assert result["storage"] is None

    # Rollback 이후 실제 DB 상태 확인
    conn = get_connection(db_path)

    try:
        latest = get_latest_reading(
            conn,
            "test-signal",
        )

        assert latest == original
        assert latest["normalized_value"] == 105
        assert count_readings(
            conn, "test-signal"
        ) == 1

    finally:
        conn.close()

def test_full_pipeline_success(tmp_path):

    # 1. 독립적인 임시 DB 생성
    db_path = tmp_path / "test_pipeline.db"
    initialize_database(db_path)

    # 2. 합성 API 응답 생성
    response = Response()
    response.status_code = 200

    response.headers["Content-Type"] = (
        "application/json"
    )

    response._content = json.dumps({
        "count": 2,
        "dateReleased": "2026-12-09T00:00:00Z",
        "vulnerabilities": [
            {"cveID": "CVE-2026-0001"},
            {"cveID": "CVE-2026-0002"},
        ],
    }).encode("utf-8")

    # 3. 외부 API 응답만 Mock 처리
    with patch(
        "services.collector.requests.get",
        return_value=response,
    ) as mock_get:

        result = run_live_pipeline(db_path)

        mock_get.assert_called_once()

    # 4. 전체 파이프라인 성공 확인
    assert result["success"] is True
    assert result["stage"] == "completed"
    assert result["error_code"] == "none"
    assert result["error_detail"] is None

    # 5. 데이터 검증 결과 확인
    processed = result["processed"]

    assert processed["success"] is True
    assert processed["status"]["freshness"] == "fresh"
    assert processed["reading"]["normalized_value"] == 2

    # 6. 저장 결과 확인
    storage = result["storage"]

    assert storage["success"] is True
    assert storage["operation"] == "INSERT"

    # 7. 실제 DB 저장 데이터 조회
    conn = get_connection(db_path)

    try:
        latest = get_latest_reading(
            conn,
            Config.SIGNAL_ID,
        )

        assert latest is not None
        assert latest["normalized_value"] == 2
        assert latest["unit"] == Config.SOURCE_UNIT

        assert (
            latest["reading_id"]
            == storage["reading_id"]
        )

        assert (
            count_readings(conn, Config.SIGNAL_ID)
            == 1
        )

        # 정규화 데이터와 실제 저장 데이터 일치 확인
        for key, value in processed["reading"].items():
            assert latest[key] == value

    finally:
        conn.close()
        
@pytest.fixture(autouse=True)
def isolate_operational_logger():
    with patch(
        "services.pipeline.record_database_failure"
    ) as mock_logger:
        yield mock_logger