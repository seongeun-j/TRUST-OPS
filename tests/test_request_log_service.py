import pytest

from database.initialize import initialize_database
from database.connection import transaction

from database.repository import (
    get_request_logs,
    get_incident_request_logs,
)

from services.incident_service import detect_incident
from services.request_log_service import record_request


SIGNAL_ID = "test-signal"

FIRST_AT = "2026-12-09T01:00:00+00:00"
COMPLETED_AT = "2026-12-09T01:00:01+00:00"
SECOND_AT = "2026-12-09T02:00:00+00:00"


# 테스트 전용 DB
@pytest.fixture
def db_path(tmp_path):

    path = tmp_path / "test_request_log.db"

    initialize_database(path)

    return path


# 테스트용 처리 결과 생성
def make_processed(
    success=True,
    error_code="none",
    http_status=200,
    signal_id=SIGNAL_ID,
    requested_at=FIRST_AT,
    completed_at=COMPLETED_AT,
):

    return {
        "signal_id": signal_id,
        "success": success,
        "error_code": error_code,
        "collection": {
            "requested_at": requested_at,
            "completed_at": completed_at,
            "http_status": http_status,
            "response_ms": 1000.0,
        },
    }


# T01. 정상 요청 기록
def test_successful_request_log(db_path):

    with transaction(db_path) as conn:

        result = record_request(
            conn,
            make_processed(),
        )

        assert result["signal_id"] == SIGNAL_ID
        assert result["result"] == "SUCCESS"
        assert result["error_code"] == "none"
        assert result["http_status"] == 200
        assert result["response_ms"] == 1000.0
        assert result["attempt_no"] == 1
        assert result["incident_id"] is None

        assert result["requested_at"] == FIRST_AT
        assert result["completed_at"] == COMPLETED_AT

    # Commit 이후 실제 저장 확인
    with transaction(db_path) as conn:

        logs = get_request_logs(conn, SIGNAL_ID)

        assert len(logs) == 1
        assert logs[0] == result


# T02. 장애 유형별 요청 기록
@pytest.mark.parametrize(
    "error_code, http_status",
    [
        ("timeout", None),
        ("auth", 401),
        ("rate_limit", 429),
        ("offline", None),
        ("schema_error", 200),
    ],
)
def test_failed_request_log(
    db_path,
    error_code,
    http_status,
):

    with transaction(db_path) as conn:

        processed = make_processed(
            success=False,
            error_code=error_code,
            http_status=http_status,
        )

        result = record_request(conn, processed)

        assert result["result"] == "FAILURE"
        assert result["error_code"] == error_code
        assert result["http_status"] == http_status
        assert result["attempt_no"] == 1


# T03. 장애와 요청 로그 연결
def test_incident_request_link(db_path):

    with transaction(db_path) as conn:

        detected = detect_incident(
            conn,
            SIGNAL_ID,
            "timeout",
            COMPLETED_AT,
        )

        incident_id = detected["incident"]["incident_id"]

        processed = make_processed(
            success=False,
            error_code="timeout",
            http_status=None,
        )

        result = record_request(
            conn,
            processed,
            incident_id=incident_id,
        )

        assert result["incident_id"] == incident_id

        logs = get_incident_request_logs(
            conn,
            incident_id,
        )

        assert len(logs) == 1
        assert logs[0] == result


# T04. 재시도 횟수 기록
def test_retry_attempt_number(db_path):

    with transaction(db_path) as conn:

        failed = make_processed(
            success=False,
            error_code="timeout",
            http_status=None,
        )

        first = record_request(
            conn,
            failed,
            attempt_no=1,
        )

        recovered = make_processed(
            requested_at=SECOND_AT,
            completed_at="2026-12-09T02:00:01+00:00",
        )

        second = record_request(
            conn,
            recovered,
            attempt_no=2,
        )

        assert first["attempt_no"] == 1
        assert first["result"] == "FAILURE"

        assert second["attempt_no"] == 2
        assert second["result"] == "SUCCESS"

        assert first["request_id"] != second["request_id"]


# T05. 최신 요청부터 정렬
def test_request_log_order(db_path):

    with transaction(db_path) as conn:

        first = record_request(
            conn,
            make_processed(),
        )

        second = record_request(
            conn,
            make_processed(
                requested_at=SECOND_AT,
                completed_at="2026-12-09T02:00:01+00:00",
            ),
        )

        logs = get_request_logs(conn, SIGNAL_ID)

        assert len(logs) == 2

        assert logs[0]["request_id"] == second["request_id"]
        assert logs[1]["request_id"] == first["request_id"]


# T06. Signal별 로그 분리
def test_request_log_signal_isolation(db_path):

    with transaction(db_path) as conn:

        record_request(
            conn,
            make_processed(signal_id="signal-a"),
        )

        record_request(
            conn,
            make_processed(signal_id="signal-b"),
        )

        logs_a = get_request_logs(conn, "signal-a")
        logs_b = get_request_logs(conn, "signal-b")

        assert len(logs_a) == 1
        assert len(logs_b) == 1

        assert logs_a[0]["signal_id"] == "signal-a"
        assert logs_b[0]["signal_id"] == "signal-b"


# T07. 조회 개수 제한
def test_request_log_limit(db_path):

    with transaction(db_path) as conn:

        for _ in range(5):

            record_request(
                conn,
                make_processed(),
            )

        logs = get_request_logs(
            conn,
            SIGNAL_ID,
            limit=2,
        )

        assert len(logs) == 2

        assert logs[0]["request_id"] > logs[1]["request_id"]


# T08. 잘못된 조회 조건 거부
@pytest.mark.parametrize(
    "limit",
    [
        0,
        -1,
        1001,
        "10",
        None,
        True,
    ],
)
def test_invalid_request_log_limit(db_path, limit):

    with transaction(db_path) as conn:

        with pytest.raises(ValueError):

            get_request_logs(
                conn,
                SIGNAL_ID,
                limit=limit,
            )