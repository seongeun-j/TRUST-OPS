from contextlib import closing
from database.lab_storage import reset_lab_database
from database.connection import get_connection
from database.lab_storage import (
    get_lab_db_path,
    initialize_lab_database,
)
from database.repository import (
    get_latest_reading,
    count_readings,
    get_system_status,
)

from services.fixture_processor import (
    process_fixture,
    LAB_SIGNAL_ID,
)
from services.operations_service import apply_processing_result
from services.comparison import compare_latest_readings
from services.retry_service import retry_once
from database.repository import get_request_logs

def run_simulation(lab_id, fixture_name, attempt_no=1):

    db_path = get_lab_db_path(lab_id)

    if not db_path.exists():
        initialize_lab_database(lab_id)

    # 공식 Fixture 처리
    processed = process_fixture(fixture_name)

    # LAB 전용 DB에 운영 결과 저장
    operations = apply_processing_result(
        processed=processed,
        db_path=db_path,
        attempt_no=attempt_no,
    )

    # 저장 결과 조회
    with closing(get_connection(db_path)) as conn:

        latest = get_latest_reading(
            conn,
            LAB_SIGNAL_ID,
        )

        row_count = count_readings(
            conn,
            LAB_SIGNAL_ID,
        )

        status = get_system_status(
            conn,
            LAB_SIGNAL_ID,
        )

    # 이전 날짜와 현재 날짜 비교
    comparison = compare_latest_readings(
        signal_id=LAB_SIGNAL_ID,
        db_path=db_path,
    )

    return {
        "lab_id": lab_id,
        "fixture_name": fixture_name,
        "success": processed["success"],
        "freshness": status["freshness"],
        "error_code": status["error_code"],
        "trust_status": status["trust_status"],
        "row_count": row_count,
        "stored_value": (
            latest["normalized_value"]
            if latest is not None
            else None
        ),
        "record_date": (
            latest["record_date"]
            if latest is not None
            else None
        ),
        "delta": comparison["delta"],
        "latest": latest,
        "comparison": comparison,
        "operations": operations,
        "processed": processed,
    }
    
def reset_simulation(lab_id):

    reset_lab_database(lab_id)

    return {
        "lab_id": lab_id,
        "success": True,
        "freshness": None,
        "error_code": None,
        "trust_status": "UNAVAILABLE",
        "row_count": 0,
        "stored_value": None,
        "record_date": None,
        "delta": None,
        "latest": None,
    }
    
def retry_simulation(lab_id):

    db_path = get_lab_db_path(lab_id)

    if not db_path.exists():
        raise ValueError("LAB session does not exist")

    with closing(get_connection(db_path)) as conn:

        status = get_system_status(
            conn,
            LAB_SIGNAL_ID,
        )

        logs = get_request_logs(
            conn,
            LAB_SIGNAL_ID,
            limit=1,
        )

    if status is None or not logs:
        return {
            "executed": False,
            "decision": {
                "allowed": False,
                "reason": "재시도할 장애가 없습니다.",
                "wait_seconds": 0,
            },
            "result": None,
        }

    error_code = status["error_code"]
    last_request = logs[0]

    # 복구 Fixture 실행
    def runner(attempt_no):

        return run_simulation(
            lab_id=lab_id,
            fixture_name="recover-d2",
            attempt_no=attempt_no,
        )

    return retry_once(
        error_code=error_code,
        runner=runner,
        completed_at=last_request["completed_at"],
        attempt_no=last_request["attempt_no"],
    )