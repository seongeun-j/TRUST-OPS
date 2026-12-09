import pytest

from database.initialize import initialize_database
from database.connection import transaction

from database.repository import (
    get_system_status,
    get_open_incidents,
)

from services.storage import save_reading_in_transaction

from services.status_service import update_system_status

from services.incident_service import (
    detect_incident,
    recover_incidents,
)


SIGNAL_ID = "test-signal"

FIRST_AT = "2026-12-09T01:00:00+00:00"
FAILED_AT = "2026-12-09T02:00:00+00:00"
RECOVERED_AT = "2026-12-09T03:00:00+00:00"
NEXT_AT = "2026-12-09T04:00:00+00:00"


# 테스트 전용 DB
@pytest.fixture
def db_path(tmp_path):

    path = tmp_path / "test_status.db"

    initialize_database(path)

    return path


# 테스트용 정상 데이터
def make_reading(value=105, fetched_at=FIRST_AT):

    return {
        "signal_id": SIGNAL_ID,
        "normalized_value": value,
        "unit": "건",
        "source_name": "Synthetic Test",
        "source_url": "https://example.com/test",
        "source_time": None,
        "fetched_at": fetched_at,
        "record_timezone": "Asia/Seoul",
        "record_date": "2026-12-09",
    }


# 상태 갱신 공통 함수
def apply_status(
    conn,
    success,
    error_code,
    timestamp,
    had_open_incident=False,
):

    return update_system_status(
        conn=conn,
        signal_id=SIGNAL_ID,
        success=success,
        error_code=error_code,
        attempted_at=timestamp,
        updated_at=timestamp,
        had_open_incident=had_open_incident,
    )


# T01. 최초 정상 데이터 저장
def test_initial_trusted_status(db_path):

    with transaction(db_path) as conn:

        saved = save_reading_in_transaction(
            conn,
            make_reading(),
        )

        status = apply_status(
            conn,
            True,
            "none",
            FIRST_AT,
        )

        assert status["trust_status"] == "TRUSTED"
        assert status["freshness"] == "fresh"
        assert status["error_code"] == "none"

        assert (
            status["last_reading_id"]
            == saved["reading_id"]
        )

    # Commit 이후 상태 확인
    with transaction(db_path) as conn:

        assert get_system_status(
            conn,
            SIGNAL_ID,
        ) == status


# T02. 정상 데이터 없이 장애 발생
def test_unavailable_status(db_path):

    with transaction(db_path) as conn:

        status = apply_status(
            conn,
            False,
            "timeout",
            FAILED_AT,
        )

        assert status["trust_status"] == "UNAVAILABLE"
        assert status["freshness"] == "stale"
        assert status["error_code"] == "timeout"
        assert status["last_reading_id"] is None


# T03. 기존 정상 데이터 보존
@pytest.mark.parametrize(
    "error_code",
    [
        "timeout",
        "auth",
        "rate_limit",
        "offline",
    ],
)
def test_degraded_status(db_path, error_code):

    with transaction(db_path) as conn:

        saved = save_reading_in_transaction(
            conn,
            make_reading(),
        )

        apply_status(
            conn,
            True,
            "none",
            FIRST_AT,
        )

        status = apply_status(
            conn,
            False,
            error_code,
            FAILED_AT,
        )

        assert status["trust_status"] == "DEGRADED"
        assert status["freshness"] == "stale"
        assert status["error_code"] == error_code

        assert (
            status["last_reading_id"]
            == saved["reading_id"]
        )


# T04. 데이터 검증 실패
def test_invalid_status(db_path):

    with transaction(db_path) as conn:

        saved = save_reading_in_transaction(
            conn,
            make_reading(),
        )

        status = apply_status(
            conn,
            False,
            "schema_error",
            FAILED_AT,
        )

        assert status["trust_status"] == "INVALID"
        assert status["freshness"] == "stale"
        assert status["error_code"] == "schema_error"

        assert (
            status["last_reading_id"]
            == saved["reading_id"]
        )


# T05. 장애 이후 정상 복구
def test_recovered_status(db_path):

    with transaction(db_path) as conn:

        save_reading_in_transaction(
            conn,
            make_reading(),
        )

        detect_incident(
            conn,
            SIGNAL_ID,
            "timeout",
            FAILED_AT,
        )

        apply_status(
            conn,
            False,
            "timeout",
            FAILED_AT,
        )

        saved = save_reading_in_transaction(
            conn,
            make_reading(120, RECOVERED_AT),
        )

        recovery = recover_incidents(
            conn,
            SIGNAL_ID,
            RECOVERED_AT,
        )

        status = apply_status(
            conn,
            True,
            "none",
            RECOVERED_AT,
            had_open_incident=recovery["recovered"],
        )

        assert recovery["recovered_count"] == 1
        assert status["trust_status"] == "RECOVERED"
        assert status["freshness"] == "fresh"
        assert status["error_code"] == "none"

        assert (
            status["last_reading_id"]
            == saved["reading_id"]
        )

        assert get_open_incidents(
            conn,
            SIGNAL_ID,
        ) == []


# T06. 복구 이후 정상 상태 전환
def test_recovered_to_trusted(db_path):

    with transaction(db_path) as conn:

        save_reading_in_transaction(
            conn,
            make_reading(),
        )

        detect_incident(
            conn,
            SIGNAL_ID,
            "timeout",
            FAILED_AT,
        )

        recovery = recover_incidents(
            conn,
            SIGNAL_ID,
            RECOVERED_AT,
        )

        recovered = apply_status(
            conn,
            True,
            "none",
            RECOVERED_AT,
            had_open_incident=recovery["recovered"],
        )

        assert recovered["trust_status"] == "RECOVERED"

        trusted = apply_status(
            conn,
            True,
            "none",
            NEXT_AT,
        )

        assert trusted["trust_status"] == "TRUSTED"
        assert trusted["last_attempt_at"] == NEXT_AT
        assert trusted["updated_at"] == NEXT_AT


# T07. 여러 장애 일괄 복구
def test_recover_multiple_incidents(db_path):

    with transaction(db_path) as conn:

        for error_code in [
            "timeout",
            "auth",
            "offline",
        ]:

            detect_incident(
                conn,
                SIGNAL_ID,
                error_code,
                FAILED_AT,
            )

        recovery = recover_incidents(
            conn,
            SIGNAL_ID,
            RECOVERED_AT,
        )

        assert recovery["recovered"] is True
        assert recovery["recovered_count"] == 3

        for incident in recovery["incidents"]:

            assert incident["status"] == "RESOLVED"

            assert (
                incident["recovered_at"]
                == RECOVERED_AT
            )

        assert get_open_incidents(
            conn,
            SIGNAL_ID,
        ) == []


# T08. 복구할 장애가 없는 경우
def test_recover_without_incidents(db_path):

    with transaction(db_path) as conn:

        recovery = recover_incidents(
            conn,
            SIGNAL_ID,
            RECOVERED_AT,
        )

        assert recovery["recovered"] is False
        assert recovery["recovered_count"] == 0
        assert recovery["incidents"] == []


# T09. Signal별 복구 독립성
def test_recovery_signal_isolation(db_path):

    with transaction(db_path) as conn:

        detect_incident(
            conn,
            SIGNAL_ID,
            "timeout",
            FAILED_AT,
        )

        detect_incident(
            conn,
            "other-signal",
            "timeout",
            FAILED_AT,
        )

        recovery = recover_incidents(
            conn,
            SIGNAL_ID,
            RECOVERED_AT,
        )

        assert recovery["recovered_count"] == 1

        assert get_open_incidents(
            conn,
            SIGNAL_ID,
        ) == []

        other_incidents = get_open_incidents(
            conn,
            "other-signal",
        )

        assert len(other_incidents) == 1
        assert other_incidents[0]["status"] == "OPEN"


# T10. 정상 데이터 없이 성공 처리 방지
def test_success_without_saved_reading(db_path):

    with transaction(db_path) as conn:

        with pytest.raises(ValueError):

            apply_status(
                conn,
                True,
                "none",
                FIRST_AT,
            )

        assert get_system_status(
            conn,
            SIGNAL_ID,
        ) is None