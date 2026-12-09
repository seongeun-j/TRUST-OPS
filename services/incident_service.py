from services.incident_policy import classify_incident

from database.repository import (
    get_open_incident,
    insert_incident,
    get_open_incidents,
    resolve_incident,
)


def detect_incident(
    conn,
    signal_id,
    error_code,
    detected_at,
):
    """
    장애를 분류하고 신규 장애를 등록한다.
    동일한 진행 중 장애가 있으면 기존 기록을 유지한다.
    """

    # 1. 장애 분류
    policy = classify_incident(error_code)

    # 2. 정상 상태는 장애 등록 제외
    if policy is None:
        return {
            "detected": False,
            "created": False,
            "incident": None,
        }

    # 3. 기존 진행 중 장애 확인
    existing = get_open_incident(
        conn,
        signal_id,
        error_code,
    )

    if existing is not None:
        return {
            "detected": True,
            "created": False,
            "incident": existing,
        }

    # 4. 신규 장애 정보 구성
    incident_data = {
        "signal_id": signal_id,
        "error_code": error_code,
        "failure_layer": policy["failure_layer"],
        "severity": policy["severity"],
        "detected_at": detected_at,
        "description": policy["description"],
    }

    # 5. 신규 장애 등록
    incident = insert_incident(
        conn,
        incident_data,
    )

    # 6. 장애 감지 결과 반환
    return {
        "detected": True,
        "created": True,
        "incident": incident,
    }


def recover_incidents(
    conn,
    signal_id,
    recovered_at,
):
    """
    정상 수집 및 검증 성공 이후
    해당 signal의 미해결 장애를 종료한다.
    """

    # 1. 진행 중인 장애 목록 조회
    open_incidents = get_open_incidents(
        conn,
        signal_id,
    )

    recovered_incidents = []

    # 2. 각 장애의 복구 상태 갱신
    for incident in open_incidents:

        recovered = resolve_incident(
            conn,
            incident["incident_id"],
            recovered_at,
        )

        if recovered is not None:
            recovered_incidents.append(recovered)

    # 3. 복구 결과 반환
    return {
        "recovered": len(recovered_incidents) > 0,
        "recovered_count": len(recovered_incidents),
        "incidents": recovered_incidents,
    }