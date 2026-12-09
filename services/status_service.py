from database.repository import (
    get_latest_reading,
    get_system_status,
    upsert_system_status,
)

from services.trust_status import determine_trust_status
from services.validator import validate_reading_status


def update_system_status(
    conn,
    signal_id,
    success,
    error_code,
    attempted_at,
    updated_at,
    had_open_incident=False,
):
    """
    현재 처리 결과를 기반으로 시스템 상태를 갱신한다.
    """

    # 1. 마지막 정상 데이터 조회
    latest = get_latest_reading(
        conn,
        signal_id,
    )

    # 2. 이전 시스템 상태 조회
    previous = get_system_status(
        conn,
        signal_id,
    )

    has_last_good_reading = latest is not None

    # 3. 성공 결과와 실제 저장 상태 확인
    if success and not has_last_good_reading:
        raise ValueError(
            "Successful result requires a saved reading"
        )

    # 4. 데이터 신뢰 상태 판단
    trust_status = determine_trust_status(
        success=success,
        error_code=error_code,
        has_last_good_reading=has_last_good_reading,
        had_open_incident=had_open_incident,
    )

    # 5. 공식 데이터 상태 구성
    if error_code == "db_error":

        # DB 장애는 공식 데이터 오류 코드와 구분
        freshness = (
            previous["freshness"]
            if previous is not None
            else None
        )

        status_error_code = (
            previous["error_code"]
            if previous is not None
            else None
        )

    else:
        freshness = "fresh" if success else "stale"
        status_error_code = error_code

    # 6. 공식 상태 스키마 검증
    if freshness is not None or status_error_code is not None:

        validate_reading_status({
            "freshness": freshness,
            "error_code": status_error_code,
        })

    # 7. 시스템 상태 구성
    status = {
        "signal_id": signal_id,
        "last_reading_id": (
            latest["reading_id"]
            if latest is not None
            else None
        ),
        "freshness": freshness,
        "error_code": status_error_code,
        "trust_status": trust_status,
        "last_attempt_at": attempted_at,
        "updated_at": updated_at,
    }

    # 8. 시스템 상태 저장
    return upsert_system_status(
        conn,
        status,
    )