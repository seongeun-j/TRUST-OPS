from contextlib import closing
from threading import Lock
from time import monotonic

from flask import Blueprint, jsonify

from config import Config
from database.connection import get_connection
from database.repository import (
    get_latest_reading,
    get_reading_history,
    get_system_status,
    count_readings,
)
from services.comparison import compare_latest_readings
from services.pipeline import run_live_pipeline


live_bp = Blueprint(
    "live",
    __name__,
    url_prefix="/api/live",
)

refresh_lock = Lock()

last_refresh_at = None

REFRESH_INTERVAL = 60


# 현재 정상 데이터 및 운영 상태 조회
@live_bp.get("/current")
def get_current():

    with closing(get_connection()) as conn:

        latest = get_latest_reading(
            conn,
            Config.SIGNAL_ID,
        )

        status = get_system_status(
            conn,
            Config.SIGNAL_ID,
        )

        row_count = count_readings(
            conn,
            Config.SIGNAL_ID,
        )

    comparison = compare_latest_readings(
        Config.SIGNAL_ID
    )

    return jsonify({
        "latest": latest,
        "status": status,
        "row_count": row_count,
        "comparison": comparison,
    })


# 전체 데이터 저장 이력 조회
@live_bp.get("/history")
def get_history():

    with closing(get_connection()) as conn:

        readings = get_reading_history(
            conn,
            Config.SIGNAL_ID,
        )

    return jsonify({
        "count": len(readings),
        "readings": readings,
    })


# 실제 외부 API 수집
@live_bp.post("/refresh")
def refresh():

    global last_refresh_at

    if not refresh_lock.acquire(blocking=False):

        return jsonify({
            "success": False,
            "message": "데이터 수집이 진행 중입니다.",
        }), 409

    try:

        now = monotonic()

        if last_refresh_at is not None:

            elapsed = now - last_refresh_at

            if elapsed < REFRESH_INTERVAL:

                return jsonify({
                    "success": False,
                    "message": "잠시 후 다시 시도해 주세요.",
                    "retry_after": max(
                        1,
                        REFRESH_INTERVAL - int(elapsed),
                    ),
                }), 429

        last_refresh_at = now

        result = run_live_pipeline()

        return jsonify({
            "success": result["success"],
            "stage": result["stage"],
            "error_code": result["error_code"],
            "storage": result["storage"],
            "system_status": result["system_status"],
        }), 200 if result["success"] else 503

    finally:

        refresh_lock.release()