import requests

from time import perf_counter
from datetime import datetime, timezone

from config import Config


# 01. UTC 시간 생성
def utc_now():

    return datetime.now(timezone.utc).isoformat()

# HTTP 상태 코드 분류
def classify_http_status(http_status):

    if http_status == 200:

        return "none", None

    if http_status in (401, 403):

        return "auth", "Authentication or access denied"

    if http_status == 429:

        return "rate_limit", "API rate limit exceeded"

    if http_status in (408, 504):

        return "timeout", "HTTP timeout response"

    if 500 <= http_status <= 599:

        return "offline", "Upstream server error"

    return "offline", "Unexpected HTTP response"

# JSON 응답 처리
def parse_json_response(response):

    content_type = response.headers.get(
        "Content-Type", ""
    )

    media_type = content_type.split(";")[0].strip().lower()

    # JSON 응답 형식 확인
    if not (
        media_type == "application/json"
        or media_type.endswith("+json")
    ):

        return None, "schema_error", "Unexpected content type"

    # JSON 변환
    try:

        data = response.json()

    except ValueError:

        return None, "schema_error", "Invalid JSON response"

    # 최상위 데이터 구조 확인
    if not isinstance(data, dict):

        return None, "schema_error", "Unexpected JSON structure"

    return data, "none", None

# 02. CISA KEV 원본 데이터 요청
def fetch_cisa_kev():

    requested_at = utc_now()
    started_at = perf_counter()

    response = None
    error_code = "none"
    error_detail = None

    try:

        response = requests.get(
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

    # 연결 시간 초과
    except requests.exceptions.ConnectTimeout:

        error_code = "timeout"
        error_detail = "Connection timeout"

    # 읽기 시간 초과
    except requests.exceptions.ReadTimeout:

        error_code = "timeout"
        error_detail = "Read timeout"

    # 기타 시간 초과
    except requests.exceptions.Timeout:

        error_code = "timeout"
        error_detail = "Request timeout"

    # 네트워크 연결 실패
    except requests.exceptions.ConnectionError:

        error_code = "offline"
        error_detail = "Connection failed"

    # 기타 요청 관련 오류
    except requests.exceptions.RequestException:

        error_code = "offline"
        error_detail = "Request failed"

    # 응답시간 계산
    response_ms = round(
        (perf_counter() - started_at) * 1000,
        2
    )

    completed_at = utc_now()

    
        # HTTP 응답 존재 여부 확인
    http_status = None
    content_type = None
    retry_after = None
    raw_data = None

    if response is not None:

        http_status = response.status_code

        content_type = response.headers.get(
            "Content-Type"
        )

        # HTTP 상태 코드 분류
        error_code, error_detail = classify_http_status(
            http_status
        )

        # Rate Limit 대기 정보 수집
        if http_status == 429:

            retry_after = response.headers.get(
                "Retry-After"
            )

        # 정상 HTTP 응답만 JSON 처리
        if error_code == "none":

            raw_data, error_code, error_detail = (
                parse_json_response(response)
            )

        # 수집 결과 반환
    return {
        "signal_id": Config.SIGNAL_ID,
        "source_url": Config.CISA_KEV_URL,
        "success": error_code == "none" and raw_data is not None,
        "requested_at": requested_at,
        "completed_at": completed_at,
        "response_ms": response_ms,
        "http_status": http_status,
        "content_type": content_type,
        "error_code": error_code,
        "error_detail": error_detail,
        "retry_after": retry_after,
        "raw_data": raw_data
    }