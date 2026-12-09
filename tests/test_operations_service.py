import sqlite3
import pytest

from unittest.mock import patch

from database.initialize import initialize_database
from database.connection import transaction

from database.repository import (
    get_latest_reading,
    get_system_status,
    get_incidents,
    get_request_logs,
    count_readings,
)

from services.operations_service import apply_processing_result
from services.request_log_service import record_request
from database.repository import get_response_actions

SIGNAL_ID = "test-signal"


@pytest.fixture
def db_path(tmp_path):
    path = tmp_path / "test_operations.db"
    initialize_database(path)
    return path


def make_processed(
    value=105,
    date="2026-12-09",
    error_code="none",
):
    timestamp = f"{date}T01:00:00+00:00"
    success = error_code == "none"

    reading = {
        "signal_id": SIGNAL_ID,
        "normalized_value": value,
        "unit": "건",
        "source_name": "Synthetic Test",
        "source_url": "https://example.com/test",
        "source_time": None,
        "fetched_at": timestamp,
        "record_timezone": "Asia/Seoul",
        "record_date": date,
    }

    return {
        "signal_id": SIGNAL_ID,
        "success": success,
        "error_code": error_code,
        "reading": reading if success else None,
        "collection": {
            "requested_at": f"{date}T00:59:59+00:00",
            "completed_at": timestamp,
            "http_status": 200 if success else None,
            "response_ms": 1000.0,
        },
    }


# T01. 정상 → 장애 → 다음 날짜 정상 복구
def test_operations_lifecycle(db_path):

    apply_processing_result(
        make_processed(),
        db_path,
    )

    failed = apply_processing_result(
        make_processed(error_code="timeout"),
        db_path,
    )

    assert failed["storage"] is None
    assert failed["system_status"]["trust_status"] == "DEGRADED"
    assert failed["incident"]["created"] is True

    with transaction(db_path) as conn:

        latest = get_latest_reading(conn, SIGNAL_ID)

        assert latest["normalized_value"] == 105
        assert count_readings(conn, SIGNAL_ID) == 1

    recovered = apply_processing_result(
        make_processed(
            value=120,
            date="2026-12-10",
        ),
        db_path,
        attempt_no=2,
    )
    
    assert recovered["recovery"]["recovered_count"] == 1
    assert recovered["system_status"]["trust_status"] == "RECOVERED"
    assert recovered["system_status"]["freshness"] == "fresh"
    assert recovered["system_status"]["error_code"] == "none"

    with transaction(db_path) as conn:
        logs = get_request_logs(conn, SIGNAL_ID)
        incidents = get_incidents(conn, SIGNAL_ID)

        assert logs[0]["attempt_no"] == 2
        
        actions = get_response_actions(
            conn,
            incidents[0]["incident_id"],
        )

        assert {
            action["action_type"]
            for action in actions
        } == {"DETECT", "RETRY", "RECOVER"}

        assert any(
            action["action_type"] == "RECOVER"
            and action["action_result"] == "SUCCESS"
            for action in actions
        )

        assert count_readings(conn, SIGNAL_ID) == 2

        latest = get_latest_reading(conn, SIGNAL_ID)
        assert latest["normalized_value"] == 120

        incidents = get_incidents(conn, SIGNAL_ID)
        assert len(incidents) == 1
        assert incidents[0]["status"] == "RESOLVED"

        logs = get_request_logs(conn, SIGNAL_ID)
        assert len(logs) == 3
        assert logs[0]["attempt_no"] == 2


# DB 전체 상태 확인
def snapshot(db_path):

    with transaction(db_path) as conn:



        return {
            "reading": get_latest_reading(conn, SIGNAL_ID),
            "count": count_readings(conn, SIGNAL_ID),
            "status": get_system_status(conn, SIGNAL_ID),
            "incidents": get_incidents(conn, SIGNAL_ID),
            "logs": get_request_logs(conn, SIGNAL_ID),
                        "actions": [
                action
                for incident in get_incidents(conn, SIGNAL_ID)
                for action in get_response_actions(
                    conn,
                    incident["incident_id"],
                )
            ],
        }


# T02~T03. 모든 저장 작업 이후 오류 발생 시 전체 Rollback
@pytest.mark.parametrize(
    "error_code",
    ["none", "auth"],
)
def test_operations_atomic_rollback(db_path, error_code):

    apply_processing_result(
        make_processed(),
        db_path,
    )

    apply_processing_result(
        make_processed(error_code="timeout"),
        db_path,
    )

    before = snapshot(db_path)

    def fail_after_write(*args, **kwargs):

        record_request(*args, **kwargs)

        raise sqlite3.OperationalError(
            "Synthetic transaction failure"
        )

    with patch(
        "services.operations_service.record_request",
        side_effect=fail_after_write,
    ):

        with pytest.raises(sqlite3.OperationalError):

            apply_processing_result(
                make_processed(
                    value=120,
                    date="2026-12-10",
                    error_code=error_code,
                ),
                db_path,
            )

    after = snapshot(db_path)

    assert after == before
    
# T04. 동시 장애 발생 시 중복 등록 방지
def test_concurrent_incident_registration(db_path):

    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    barrier = Barrier(2)

    def run_failure():

        barrier.wait(timeout=5)

        return apply_processing_result(
            make_processed(error_code="timeout"),
            db_path,
        )

    with ThreadPoolExecutor(max_workers=2) as executor:

        first = executor.submit(run_failure)
        second = executor.submit(run_failure)

        results = [
            first.result(timeout=15),
            second.result(timeout=15),
        ]

    assert sum(
        result["incident"]["created"]
        for result in results
    ) == 1

    with transaction(db_path) as conn:

        incidents = get_incidents(conn, SIGNAL_ID)
        logs = get_request_logs(conn, SIGNAL_ID)

        assert len(incidents) == 1
        assert incidents[0]["status"] == "OPEN"

        assert len(logs) == 2

        assert all(
            log["incident_id"] == incidents[0]["incident_id"]
            for log in logs
        )