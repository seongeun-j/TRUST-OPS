from database.connection import transaction
from database.repository import (
    upsert_reading,
    get_reading_by_date,
)
from services.validator import validate_normalized_reading


def save_validated_reading(reading, db_path=None):
    """
    검증된 데이터를 데이터베이스에 안전하게 저장한다.

    동일 날짜: 기존 레코드 갱신
    새로운 날짜: 신규 레코드 생성
    저장 실패: 트랜잭션 롤백
    """

    # 1. 저장 직전 데이터 재검증
    validate_normalized_reading(reading)

    # 2. 트랜잭션 시작
    with transaction(db_path) as conn:

        # 3. 동일 날짜의 기존 데이터 확인
        existing_reading = get_reading_by_date(
            conn,
            reading["signal_id"],
            reading["record_date"],
        )

        # 4. 신규 저장 또는 기존 데이터 갱신
        reading_id = upsert_reading(conn, reading)

        # 5. 저장된 데이터 조회
        saved_reading = get_reading_by_date(
            conn,
            reading["signal_id"],
            reading["record_date"],
        )

        # 6. 저장 유형 구분
        operation = (
            "INSERT"
            if existing_reading is None
            else "UPDATE"
        )

        # 7. 저장 결과 구성
        result = {
            "success": True,
            "operation": operation,
            "reading_id": reading_id,
            "reading": saved_reading,
        }

    return result