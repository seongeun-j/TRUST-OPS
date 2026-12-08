import json
import pytest
import requests

from unittest.mock import patch
from config import Config
from services.collector import (
    fetch_cisa_kev,
    classify_http_status
)


# 테스트용 HTTP 응답 생성
def make_response(
    status=200,
    content_type="application/json",
    body=b'{"count": 1815}',
    headers=None
):

    response = requests.Response()
    response.status_code = status
    response.headers["Content-Type"] = content_type
    response._content = body

    if headers:
        response.headers.update(headers)

    return response


# 1. 정상 데이터 수집
def test_successful_collection():

    response = make_response()

    with patch(
        "services.collector.requests.get",
        return_value=response
    ):
        result = fetch_cisa_kev()

    assert result["success"] is True
    assert result["http_status"] == 200
    assert result["error_code"] == "none"
    assert result["raw_data"]["count"] == 1815


# 2. HTTP 상태 코드 분류
@pytest.mark.parametrize(
    "status, expected",
    [
        (200, "none"),
        (401, "auth"),
        (403, "auth"),
        (429, "rate_limit"),
        (408, "timeout"),
        (504, "timeout"),
        (500, "offline"),
        (503, "offline"),
        (302, "offline"),
    ]
)
def test_http_status_classification(status, expected):

    error_code, _ = classify_http_status(status)

    assert error_code == expected


# 3. 인증 및 접근 오류
@pytest.mark.parametrize("status", [401, 403])
def test_auth_failure(status):

    response = make_response(status=status)

    with patch(
        "services.collector.requests.get",
        return_value=response
    ):
        result = fetch_cisa_kev()

    assert result["success"] is False
    assert result["error_code"] == "auth"
    assert result["http_status"] == status
    assert result["raw_data"] is None


# 4. Rate Limit 처리
def test_rate_limit():

    response = make_response(
        status=429,
        headers={"Retry-After": "60"}
    )

    with patch(
        "services.collector.requests.get",
        return_value=response
    ):
        result = fetch_cisa_kev()

    assert result["success"] is False
    assert result["error_code"] == "rate_limit"
    assert result["retry_after"] == "60"
    assert result["raw_data"] is None


# 5. 네트워크 예외 처리
@pytest.mark.parametrize(
    "exception, expected",
    [
        (requests.exceptions.ConnectTimeout(), "timeout"),
        (requests.exceptions.ReadTimeout(), "timeout"),
        (requests.exceptions.Timeout(), "timeout"),
        (requests.exceptions.ConnectionError(), "offline"),
        (requests.exceptions.RequestException(), "offline"),
    ]
)
def test_network_failure(exception, expected):

    with patch(
        "services.collector.requests.get",
        side_effect=exception
    ):
        result = fetch_cisa_kev()

    assert result["success"] is False
    assert result["error_code"] == expected
    assert result["http_status"] is None
    assert result["raw_data"] is None


# 6. 비정상 JSON 응답 처리
@pytest.mark.parametrize(
    "content_type, body, expected_detail",
    [
        (
            "text/html",
            b"<html>Error Page</html>",
            "Unexpected content type"
        ),
        (
            "application/json",
            b"{invalid json}",
            "Invalid JSON response"
        ),
        (
            "application/json",
            b"[100, 105, 120]",
            "Unexpected JSON structure"
        ),
    ]
)
def test_invalid_json(
    content_type,
    body,
    expected_detail
):

    response = make_response(
        content_type=content_type,
        body=body
    )

    with patch(
        "services.collector.requests.get",
        return_value=response
    ):
        result = fetch_cisa_kev()

    assert result["success"] is False
    assert result["http_status"] == 200
    assert result["error_code"] == "schema_error"
    assert result["error_detail"] == expected_detail
    assert result["raw_data"] is None


# 7. 수집 메타데이터 검증
def test_collection_metadata():

    with patch(
        "services.collector.requests.get",
        return_value=make_response()
    ):
        result = fetch_cisa_kev()

    assert result["signal_id"] == Config.SIGNAL_ID
    assert result["source_url"] == Config.CISA_KEV_URL
    assert result["requested_at"]
    assert result["completed_at"]
    assert result["response_ms"] >= 0


# 8. 안전한 API 요청 설정 검증
def test_request_configuration():

    with patch(
        "services.collector.requests.get",
        return_value=make_response()
    ) as mock_get:

        fetch_cisa_kev()

    mock_get.assert_called_once_with(
        Config.CISA_KEV_URL,
        timeout=(
            Config.API_CONNECT_TIMEOUT,
            Config.API_READ_TIMEOUT
        ),
        allow_redirects=False,
        headers={
            "Accept": "application/json",
            "User-Agent": "TRUST-OPS/1.0"
        }
    )


# 9. 반환 데이터 JSON 변환 검증
def test_json_serializable():

    with patch(
        "services.collector.requests.get",
        return_value=make_response()
    ):
        result = fetch_cisa_kev()

    serialized = json.dumps(result)
    restored = json.loads(serialized)

    assert restored == result
    assert "response" not in result