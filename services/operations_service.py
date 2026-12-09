from datetime import datetime, timezone

from database.connection import transaction
from database.repository import get_open_incidents

from services.storage import save_reading_in_transaction

from services.incident_service import (
    detect_incident,
    recover_incidents,
)

from services.status_service import update_system_status
from services.request_log_service import record_request
from services.response_policy import get_response_policy
from services.response_service import record_response_action

def apply_processing_result(
    processed,
    db_path=None,
    attempt_no=1,
):
    """
    수집 및 검증 결과를 기반으로 데이터 저장,
    장애 관리, 시스템 상태, 요청 로그를 통합 처리한다.
    """

    # 1. 기본 처리 정보
    signal_id = processed["signal_id"]
    success = processed["success"]
    error_code = processed["error_code"]

    collection = processed["collection"]

    attempted_at = collection["requested_at"]
    completed_at = collection["completed_at"]

    # 2. 반환 결과 초기화
    result = {
        "storage": None,
        "incident": None,
        "recovery": None,
        "system_status": None,
        "request_log": None,
    }

    # 3. 통합 트랜잭션 시작
    with transaction(db_path, immediate=True) as conn:

        # 기존 미해결 장애 확인
        open_incidents = get_open_incidents(
            conn,
            signal_id,
        )

        had_open_incident = bool(open_incidents)

        incident_id = None

        # ==================================
        # 4. 정상 처리
        # ==================================
        if success:

            # 정상 데이터 저장
            result["storage"] = (
                save_reading_in_transaction(
                    conn,
                    processed["reading"],
                )
            )

            # 기존 장애 복구
            result["recovery"] = recover_incidents(
                conn,
                signal_id,
                datetime.now(timezone.utc).isoformat(),
            )

            # 복구된 장애와 요청 로그 연결
            recovered = result["recovery"]["incidents"]

            if recovered:
                incident_id = recovered[0]["incident_id"]

                for recovered_incident in recovered:

                    record_response_action(
                        conn=conn,
                        incident_id=recovered_incident["incident_id"],
                        action_type="RECOVER",
                        action_result="SUCCESS",
                        executed_at=recovered_incident["recovered_at"],
                        description="정상 데이터 저장 및 장애 복구 완료",
                    )

        # ==================================
        # 5. 장애 처리
        # ==================================
        else:

            # 신규 장애 등록 또는 기존 장애 유지
            result["incident"] = detect_incident(
                conn,
                signal_id,
                error_code,
                completed_at,
            )

            incident = result["incident"]["incident"]

            if incident is not None:
                incident_id = incident["incident_id"]

                policy = get_response_policy(error_code)

                record_response_action(
                    conn=conn,
                    incident_id=incident_id,
                    action_type="DETECT",
                    action_result="SUCCESS",
                    executed_at=completed_at,
                    description="장애 감지",
                )

                record_response_action(
                    conn=conn,
                    incident_id=incident_id,
                    action_type=policy["action"],
                    action_result="PENDING",
                    executed_at=completed_at,
                    description=policy["message"],
                )

        # ==================================
        # 6. 시스템 상태 갱신
        # ==================================
        result["system_status"] = update_system_status(
            conn=conn,
            signal_id=signal_id,
            success=success,
            error_code=error_code,
            attempted_at=attempted_at,
            updated_at=datetime.now(timezone.utc).isoformat(),
            had_open_incident=had_open_incident,
        )

        # ==================================
        # 7. API 요청 로그 저장
        # ==================================
        result["request_log"] = record_request(
            conn=conn,
            processed=processed,
            incident_id=incident_id,
            attempt_no=attempt_no,
        )

    # 8. Commit 완료 후 결과 반환
    return result