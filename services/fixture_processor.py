from datetime import datetime, timedelta

from services.fixture_loader import load_fixture
from services.collector import classify_http_status
from services.validator import (
    validate_normalized_reading,
    validate_reading_status,
    DataValidationError,
)


LAB_SIGNAL_ID = "aleph-demo-index"


def process_fixture(fixture_name):

    fixture = load_fixture(fixture_name)

    transport = fixture["transport"]
    payload = fixture["payload"]

    mode = transport["mode"]
    http_status = transport["status"]
    delay_ms = transport["delay_ms"]
    deadline_ms = transport["deadline_ms"]

    completed_at = datetime.fromisoformat(
        fixture["virtual_now"]
    )

    response_ms = min(delay_ms, deadline_ms)

    requested_at = completed_at - timedelta(
        milliseconds=response_ms
    )

    # 장애 유형 판단
    if mode == "offline":
        error_code = "offline"

    elif mode == "timeout" or delay_ms > deadline_ms:
        error_code = "timeout"

    else:
        error_code, _ = classify_http_status(http_status)

    stage = "collector"
    reading = None

    # 정상 응답 데이터 검증
    if error_code == "none":

        stage = "schema_validation"

        try:
            validate_normalized_reading(payload)

        except DataValidationError:
            error_code = "schema_error"

        else:
            reading = payload
            stage = "completed"

    success = error_code == "none"

    status = {
        "freshness": "fresh" if success else "stale",
        "error_code": error_code,
    }

    validate_reading_status(status)

    headers = {
        key.lower(): value
        for key, value in transport["headers"].items()
    }

    return {
        "signal_id": LAB_SIGNAL_ID,
        "success": success,
        "stage": stage,
        "reading": reading,
        "status": status,
        "error_code": error_code,
        "error_detail": None if success else error_code,
        "collection": {
            "requested_at": requested_at.isoformat(),
            "completed_at": completed_at.isoformat(),
            "http_status": http_status,
            "response_ms": response_ms,
            "retry_after": headers.get("retry-after"),
        },
    }