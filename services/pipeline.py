import sqlite3

from services.processor import process_live_reading
from services.operations_service import apply_processing_result
from services.operational_logger import record_database_failure


def run_live_pipeline(db_path=None, attempt_no=1):
    """
    실제 API 수집, 데이터 검증, 저장 및
    장애 관리와 운영 기록을 통합 처리한다.
    """

    # 1. API 수집 및 데이터 검증
    processed = process_live_reading()

    # 2. 파이프라인 결과 초기화
    result = {
        "success": False,
        "stage": processed["stage"],
        "error_code": processed["error_code"],
        "error_detail": processed["error_detail"],
        "processed": processed,
        "storage": None,
        "incident": None,
        "recovery": None,
        "system_status": None,
        "request_log": None,
    }

    # 3. 데이터 및 운영 기록 통합 처리
    try:

        operations = apply_processing_result(
            processed=processed,
            db_path=db_path,
            attempt_no=attempt_no,
        )

    # 4. DB 처리 실패
    except (sqlite3.Error, OSError) as error:

        result["stage"] = "storage"
        result["error_code"] = "db_error"

        result["error_detail"] = (
            f"Database storage failed: "
            f"{type(error).__name__}"
        )

        # DB와 독립적인 대체 운영 로그
        record_database_failure(
            signal_id=processed["signal_id"],
            stage="storage",
            error=error,
            processed=processed,
        )

        return result

    # 5. 운영 처리 결과 반영
    result.update(operations)

    # 6. 수집 또는 검증 실패
    if not processed["success"]:
        return result

    # 7. 전체 처리 성공
    result["success"] = True
    result["stage"] = "completed"
    result["error_code"] = "none"
    result["error_detail"] = None

    return result