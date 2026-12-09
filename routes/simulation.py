from threading import Lock

from flask import Blueprint, jsonify, request, session

from database.lab_storage import create_lab_id
from services.fixture_loader import FIXTURE_NAMES
from services.simulation_service import (
    run_simulation,
    reset_simulation,
    retry_simulation,
)


simulation_bp = Blueprint(
    "simulation",
    __name__,
    url_prefix="/api/simulation",
)

lab_lock = Lock()


def get_session_lab_id():

    if "lab_id" not in session:
        session["lab_id"] = create_lab_id()

    return session["lab_id"]


# Fixture 실행
@simulation_bp.post("/run")
def run():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "message": "잘못된 요청입니다.",
        }), 400

    fixture_name = data.get("fixture_name")

    if fixture_name not in FIXTURE_NAMES:
        return jsonify({
            "success": False,
            "message": "지원하지 않는 Fixture입니다.",
        }), 400

    with lab_lock:

        result = run_simulation(
            get_session_lab_id(),
            fixture_name,
        )

    return jsonify(result)


# LAB 초기화
@simulation_bp.post("/reset")
def reset():

    with lab_lock:

        result = reset_simulation(
            get_session_lab_id()
        )

    return jsonify(result)


# 장애 재시도
@simulation_bp.post("/retry")
def retry():

    with lab_lock:

        try:
            result = retry_simulation(
                get_session_lab_id()
            )

        except ValueError:
            return jsonify({
                "executed": False,
                "message": "재시도할 장애가 없습니다.",
            }), 400

    return jsonify(result)