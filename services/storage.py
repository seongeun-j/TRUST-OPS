from database.connection import transaction

from database.repository import (
    upsert_reading,
    get_reading_by_date,
)

from services.validator import validate_normalized_reading


def save_reading_in_transaction(conn, reading):
    """
    전달받은 트랜잭션 안에서 검증된 데이터를 저장한다.

    Commit과 Rollback은 상위 서비스에서 관리한다.
    """

    # 1. 데이터 검증
    validate_normalized_reading(reading)

    # 2. 기존 데이터 조회
    existing_reading = get_reading_by_date(
        conn,
        reading["signal_id"],
        reading["record_date"],
    )

    # 3. 데이터 저장
    reading_id = upsert_reading(
        conn,
        reading,
    )

    # 4. 저장된 데이터 조회
    saved_reading = get_reading_by_date(
        conn,
        reading["signal_id"],
        reading["record_date"],
    )

    # 5. 저장 유형 구분
    operation = (
        "INSERT"
        if existing_reading is None
        else "UPDATE"
    )

    # 6. 저장 결과 반환
    return {
        "success": True,
        "operation": operation,
        "reading_id": reading_id,
        "reading": saved_reading,
    }


def save_validated_reading(reading, db_path=None):
    """
    독립적인 트랜잭션으로 데이터를 저장한다.
    기존 STEP 12 인터페이스를 유지한다.
    """

    with transaction(db_path) as conn:

        result = save_reading_in_transaction(
            conn,
            reading,
        )

    return result