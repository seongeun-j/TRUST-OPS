import pytest

from database.initialize import initialize_database
from database.connection import transaction

from database.repository import (
    get_incidents,
    get_open_incidents,
)

from services.incident_service import (
    detect_incident,
    recover_incidents,
)


SIGNAL_ID = "test-signal"

DETECTED_AT = "2026-12-09T01:00:00+00:00"
SECOND_AT = "2026-12-09T02:00:00+00:00"
RECOVERED_AT = "2026-12-09T03:00:00+00:00"
RECURRED_AT = "2026-12-09T04:00:00+00:00"


# 테스트 전용 DB 생성
@pytest.fixture
def db_path(tmp_path):

    path = tmp_path / "test_incident.db"

    initialize_database(path)

    return path


# T01. 정상 상태는 장애 등록 제외
def test_no_incident_created(db_path):

    with transaction(db_path) as conn:

        result = detect_incident(
            conn,
            SIGNAL_ID,
            "none",
            DETECTED_AT,
        )

        assert result["detected"] is False
        assert result["created"] is False
        assert result["incident"] is None

        assert get_incidents(conn, SIGNAL_ID) == []


# T02. 신규 장애 등록
@pytest.mark.parametrize(
    "error_code, layer, severity",
    [
        ("timeout", "NETWORK", "MEDIUM"),
        ("auth", "ACCESS", "HIGH"),
        ("rate_limit", "API", "MEDIUM"),
        ("offline", "NETWORK", "HIGH"),
        ("schema_error", "DATA", "HIGH"),
        ("db_error", "STORAGE", "HIGH"),
    ],
)
def test_create_incident(
    db_path,
    error_code,
    layer,
    severity,
):

    with transaction(db_path) as conn:

        result = detect_incident(
            conn,
            SIGNAL_ID,
            error_code,
            DETECTED_AT,
        )

        incident = result["incident"]

        assert result["detected"] is True
        assert result["created"] is True

        assert incident["signal_id"] == SIGNAL_ID
        assert incident["error_code"] == error_code
        assert incident["failure_layer"] == layer
        assert incident["severity"] == severity
        assert incident["status"] == "OPEN"
        assert incident["detected_at"] == DETECTED_AT
        assert incident["recovered_at"] is None

    # Commit 이후 실제 저장 여부 확인
    with transaction(db_path) as conn:

        incidents = get_incidents(conn, SIGNAL_ID)

        assert len(incidents) == 1
        assert incidents[0] == incident


# T03. 동일 장애 중복 등록 방지
def test_prevent_duplicate_incident(db_path):

    with transaction(db_path) as conn:

        first = detect_incident(
            conn,
            SIGNAL_ID,
            "timeout",
            DETECTED_AT,
        )

        second = detect_incident(
            conn,
            SIGNAL_ID,
            "timeout",
            SECOND_AT,
        )

        assert first["created"] is True
        assert second["created"] is False
        assert second["detected"] is True

        assert (
            first["incident"]
            == second["incident"]
        )

        incidents = get_open_incidents(
            conn,
            SIGNAL_ID,
        )

        assert len(incidents) == 1

        assert (
            incidents[0]["detected_at"]
            == DETECTED_AT
        )


# T04. 다른 유형의 장애는 별도 등록
def test_different_incident_types(db_path):

    with transaction(db_path) as conn:

        first = detect_incident(
            conn,
            SIGNAL_ID,
            "timeout",
            DETECTED_AT,
        )

        second = detect_incident(
            conn,
            SIGNAL_ID,
            "auth",
            SECOND_AT,
        )

        assert first["created"] is True
        assert second["created"] is True

        assert (
            first["incident"]["incident_id"]
            != second["incident"]["incident_id"]
        )

        incidents = get_open_incidents(
            conn,
            SIGNAL_ID,
        )

        assert len(incidents) == 2

        assert {
            incident["error_code"]
            for incident in incidents
        } == {"timeout", "auth"}


# T05. Signal별 장애 독립 관리
def test_incident_signal_isolation(db_path):

    with transaction(db_path) as conn:

        first = detect_incident(
            conn,
            "signal-a",
            "timeout",
            DETECTED_AT,
        )

        second = detect_incident(
            conn,
            "signal-b",
            "timeout",
            SECOND_AT,
        )

        assert first["created"] is True
        assert second["created"] is True

        incidents_a = get_open_incidents(
            conn,
            "signal-a",
        )

        incidents_b = get_open_incidents(
            conn,
            "signal-b",
        )

        assert len(incidents_a) == 1
        assert len(incidents_b) == 1

        assert incidents_a[0]["signal_id"] == "signal-a"
        assert incidents_b[0]["signal_id"] == "signal-b"

        assert (
            incidents_a[0]["incident_id"]
            != incidents_b[0]["incident_id"]
        )


# T06. 복구 이후 동일 장애 재발
def test_incident_recurrence(db_path):

    with transaction(db_path) as conn:

        first = detect_incident(
            conn,
            SIGNAL_ID,
            "timeout",
            DETECTED_AT,
        )

        recovery = recover_incidents(
            conn,
            SIGNAL_ID,
            RECOVERED_AT,
        )

        assert recovery["recovered"] is True
        assert recovery["recovered_count"] == 1

        assert get_open_incidents(
            conn,
            SIGNAL_ID,
        ) == []

        second = detect_incident(
            conn,
            SIGNAL_ID,
            "timeout",
            RECURRED_AT,
        )

        assert second["created"] is True

        assert (
            first["incident"]["incident_id"]
            != second["incident"]["incident_id"]
        )

        incidents = get_incidents(
            conn,
            SIGNAL_ID,
        )

        assert len(incidents) == 2

        by_id = {
            incident["incident_id"]: incident
            for incident in incidents
        }

        original = by_id[
            first["incident"]["incident_id"]
        ]

        new = by_id[
            second["incident"]["incident_id"]
        ]

        assert original["status"] == "RESOLVED"
        assert original["recovered_at"] == RECOVERED_AT

        assert new["status"] == "OPEN"
        assert new["recovered_at"] is None