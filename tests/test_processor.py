import json
import pytest

from unittest.mock import patch

from requests import Response

from requests.exceptions import (
    ConnectTimeout,
    ReadTimeout,
    ConnectionError
)

from services.processor import process_live_reading


# 테스트용 HTTP 응답 생성
def make_response(
    status_code=200,
    data=None,
    content_type="application/json"
):

    response = Response()

    response.status_code = status_code
    response.headers["Content-Type"] = content_type

    if data is None:

        data = {
            "count": 2,
            "dateReleased": "2026-12-07T17:52:49Z",
            "vulnerabilities": [{}, {}]
        }

    response._content = json.dumps(data).encode("utf-8")

    return response


# ========================================
# 1. 정상 파이프라인 검증
# ========================================


def test_successful_pipeline():

    response = make_response()

    with patch(
        "services.collector.requests.get",
        return_value=response
    ):

        result = process_live_reading()

    assert result["success"] is True
    assert result["stage"] == "completed"
    assert result["error_code"] == "none"
    assert result["error_detail"] is None

    assert result["reading"]["normalized_value"] == 2

    assert result["status"] == {
        "freshness": "fresh",
        "error_code": "none"
    }

    assert result["collection"]["http_status"] == 200


# ========================================
# 2. HTTP 장애 검증
# ========================================


@pytest.mark.parametrize(
    "status_code, expected_error",
    [
        (401, "auth"),
        (403, "auth"),
        (429, "rate_limit"),
        (408, "timeout"),
        (504, "timeout"),
        (500, "offline"),
        (503, "offline")
    ]
)
def test_http_failure_pipeline(
    status_code,
    expected_error
):

    response = make_response(
        status_code=status_code
    )

    with patch(
        "services.collector.requests.get",
        return_value=response
    ):

        result = process_live_reading()

    assert result["success"] is False
    assert result["stage"] == "collector"
    assert result["reading"] is None
    assert result["error_code"] == expected_error

    assert result["status"] == {
        "freshness": "stale",
        "error_code": expected_error
    }

    assert result["collection"]["http_status"] == status_code


# ========================================
# 3. 네트워크 장애 검증
# ========================================


@pytest.mark.parametrize(
    "exception, expected_error",
    [
        (ConnectTimeout(), "timeout"),
        (ReadTimeout(), "timeout"),
        (ConnectionError(), "offline")
    ]
)
def test_network_failure_pipeline(
    exception,
    expected_error
):

    with patch(
        "services.collector.requests.get",
        side_effect=exception
    ):

        result = process_live_reading()

    assert result["success"] is False
    assert result["stage"] == "collector"
    assert result["reading"] is None
    assert result["error_code"] == expected_error
    assert result["status"]["freshness"] == "stale"

    assert result["collection"]["http_status"] is None


# ========================================
# 4. 원본 데이터 검증 실패
# ========================================


@pytest.mark.parametrize(
    "raw_data",
    [
        {"count": "2", "vulnerabilities": []},
        {"count": -1, "vulnerabilities": []},
        {"count": True, "vulnerabilities": []},
        {"count": 3, "vulnerabilities": [{}, {}]},
        {"count": 2},
        {"vulnerabilities": []}
    ]
)
def test_raw_validation_failure(raw_data):

    response = make_response(data=raw_data)

    with patch(
        "services.collector.requests.get",
        return_value=response
    ):

        result = process_live_reading()

    assert result["collection"]["success"] is True
    assert result["collection"]["http_status"] == 200

    assert result["success"] is False
    assert result["stage"] == "raw_validation"
    assert result["reading"] is None
    assert result["error_code"] == "schema_error"
    assert result["status"]["freshness"] == "stale"


# ========================================
# 5. 공식 Schema 검증 실패
# ========================================


@pytest.mark.parametrize(
    "source_time",
    [
        "invalid-date",
        "2026-02-30T10:00:00Z",
        12345
    ]
)
def test_schema_validation_failure(source_time):

    response = make_response(
        data={
            "count": 2,
            "dateReleased": source_time,
            "vulnerabilities": [{}, {}]
        }
    )

    with patch(
        "services.collector.requests.get",
        return_value=response
    ):

        result = process_live_reading()

    assert result["collection"]["success"] is True
    assert result["success"] is False
    assert result["stage"] == "schema_validation"
    assert result["reading"] is None
    assert result["error_code"] == "schema_error"
    assert result["status"]["freshness"] == "stale"


# ========================================
# 6. 비정상 응답 형식 차단
# ========================================


def test_invalid_content_type():

    response = make_response(
        content_type="text/html"
    )

    with patch(
        "services.collector.requests.get",
        return_value=response
    ):

        result = process_live_reading()

    assert result["success"] is False
    assert result["stage"] == "collector"
    assert result["reading"] is None
    assert result["error_code"] == "schema_error"


def test_invalid_json_response():

    response = make_response()

    response._content = b"{invalid json"

    with patch(
        "services.collector.requests.get",
        return_value=response
    ):

        result = process_live_reading()

    assert result["success"] is False
    assert result["stage"] == "collector"
    assert result["reading"] is None
    assert result["error_code"] == "schema_error"


# ========================================
# 7. 응답 데이터 구조 검증
# ========================================


def test_raw_data_not_exposed():

    response = make_response()

    with patch(
        "services.collector.requests.get",
        return_value=response
    ):

        result = process_live_reading()

    assert "raw_data" not in result
    assert "raw_data" not in result["collection"]


def test_result_json_serializable():

    response = make_response()

    with patch(
        "services.collector.requests.get",
        return_value=response
    ):

        result = process_live_reading()

    serialized = json.dumps(
        result,
        ensure_ascii=False,
        allow_nan=False
    )

    restored = json.loads(serialized)

    assert restored == result


# ========================================
# 8. Rate Limit 응답 정보 유지
# ========================================


def test_retry_after_preserved():

    response = make_response(status_code=429)

    response.headers["Retry-After"] = "60"

    with patch(
        "services.collector.requests.get",
        return_value=response
    ):

        result = process_live_reading()

    assert result["success"] is False
    assert result["error_code"] == "rate_limit"
    assert result["collection"]["retry_after"] == "60"
    assert result["reading"] is None