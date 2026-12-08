import sqlite3

from services.processor import process_live_reading
from services.storage import save_validated_reading


def run_live_pipeline(db_path=None):
    """
    실제 API 데이터 수집부터 검증 및 저장까지 수행한다.
    """

    # 1. 데이터 수집 및 검증
    processed = process_live_reading()

    # 2. 파이프라인 결과 구성
    result = {
        "success": False,
        "stage": processed["stage"],
        "error_code": processed["error_code"],
        "error_detail": processed["error_detail"],
        "processed": processed,
        "storage": None,
    }

    # 3. 수집 또는 검증 실패 시 저장 중단
    if not processed["success"]:
        return result

    # 4. 데이터베이스 저장
    result["stage"] = "storage"

    try:
        saved = save_validated_reading(
            processed["reading"],
            db_path=db_path,
        )

    except (sqlite3.Error, OSError) as error:

        result["error_code"] = "db_error"
        result["error_detail"] = (
            f"Database storage failed: "
            f"{type(error).__name__}"
        )

        return result

    # 5. 최종 성공 결과 반환
    result["success"] = True
    result["stage"] = "completed"
    result["storage"] = saved

    return result