from contextlib import closing

from database.connection import get_connection


def compare_latest_readings(signal_id, db_path=None):
    """
    동일한 signal_id의 최근 두 날짜 데이터를 비교한다.
    """

    # 1. 최근 두 개의 저장 기록 조회
    with closing(get_connection(db_path)) as conn:

        rows = conn.execute(
            """
            SELECT *
            FROM readings
            WHERE signal_id = ?
            ORDER BY record_date DESC
            LIMIT 2
            """,
            (signal_id,),
        ).fetchall()

    # 2. 현재 및 이전 기록 구분
    current = dict(rows[0]) if len(rows) >= 1 else None
    previous = dict(rows[1]) if len(rows) >= 2 else None

    # 3. 기본 비교 결과
    result = {
        "signal_id": signal_id,
        "comparison_status": "insufficient",
        "current": current,
        "previous": previous,
        "delta": None,
        "magnitude": None,
        "direction": None,
        "unit": None,
    }

    # 4. 비교 대상 부족
    if current is None or previous is None:
        return result

    # 5. 단위 불일치 확인
    if current["unit"] != previous["unit"]:
        result["comparison_status"] = "unit_mismatch"
        return result

    # 6. 변화량 계산
    delta = (
        current["normalized_value"]
        - previous["normalized_value"]
    )

    # 7. 변화 방향 구분
    if delta > 0:
        direction = "increase"

    elif delta < 0:
        direction = "decrease"

    else:
        direction = "unchanged"

    # 8. 최종 비교 결과
    result.update({
        "comparison_status": "comparable",
        "delta": delta,
        "magnitude": abs(delta),
        "direction": direction,
        "unit": current["unit"],
    })

    return result