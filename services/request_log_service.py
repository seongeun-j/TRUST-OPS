from database.repository import insert_request_log


def record_request(
    conn,
    processed,
    incident_id=None,
    attempt_no=1,
):
    """
    API 수집 및 데이터 검증 결과를
    요청 로그 테이블에 기록한다.
    """

    # 1. Collector 수집 정보 확인
    collection = processed["collection"]

    # 2. 요청 처리 결과 확인
    success = processed["success"]
    error_code = processed["error_code"]

    # 3. 요청 로그 데이터 구성
    request_log = {
        "incident_id": incident_id,
        "signal_id": processed["signal_id"],
        "requested_at": collection["requested_at"],
        "completed_at": collection["completed_at"],
        "http_status": collection["http_status"],
        "response_ms": collection["response_ms"],
        "result": "SUCCESS" if success else "FAILURE",
        "error_code": error_code,
        "attempt_no": attempt_no,
    }

    # 4. 요청 로그 저장
    return insert_request_log(
        conn,
        request_log,
    )