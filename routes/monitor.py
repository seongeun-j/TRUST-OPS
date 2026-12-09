from contextlib import closing

from flask import Blueprint, jsonify

from config import Config
from database.connection import get_connection
from database.repository import (
    get_incidents,
    get_request_logs,
    get_response_actions,
    get_incident_by_id,
    get_incident_request_logs
)


monitor_bp = Blueprint(
    "monitor",
    __name__,
    url_prefix="/api/monitor",
)


# 운영 관제 지표
@monitor_bp.get("/metrics")
def get_metrics():

    with closing(get_connection()) as conn:

        logs = get_request_logs(
            conn,
            Config.SIGNAL_ID,
            limit=100,
        )

        incidents = get_incidents(
            conn,
            Config.SIGNAL_ID,
        )

    total = len(logs)

    success = sum(
        log["result"] == "SUCCESS"
        for log in logs
    )

    failure = total - success

    success_rate = (
        round(success / total * 100, 2)
        if total else None
    )

    average_response_ms = (
        round(
            sum(log["response_ms"] for log in logs)
            / total,
            2,
        )
        if total else None
    )

    open_count = sum(
        incident["status"] == "OPEN"
        for incident in incidents
    )

    resolved_count = sum(
        incident["status"] == "RESOLVED"
        for incident in incidents
    )

    return jsonify({
        "total_requests": total,
        "successful_requests": success,
        "failed_requests": failure,
        "success_rate": success_rate,
        "average_response_ms": average_response_ms,
        "total_incidents": len(incidents),
        "open_incidents": open_count,
        "resolved_incidents": resolved_count,
        "sample_limit": 100,
    })


# 장애 및 대응 이력
@monitor_bp.get("/incidents")
def get_incident_history():

    with closing(get_connection()) as conn:

        incidents = get_incidents(
            conn,
            Config.SIGNAL_ID,
        )

        for incident in incidents:

            incident["actions"] = get_response_actions(
                conn,
                incident["incident_id"],
            )

    return jsonify({
        "count": len(incidents),
        "incidents": incidents,
    })


# 최근 요청 기록
@monitor_bp.get("/events")
def get_events():

    with closing(get_connection()) as conn:

        logs = get_request_logs(
            conn,
            Config.SIGNAL_ID,
            limit=100,
        )

    return jsonify({
        "count": len(logs),
        "events": logs,
    })
# 장애 상세 및 대응 이력 조회
@monitor_bp.get("/incidents/<int:incident_id>")
def get_incident_detail(incident_id):

    with closing(get_connection()) as conn:

        incident = get_incident_by_id(conn, incident_id)

        if incident is None or incident["signal_id"] != Config.SIGNAL_ID:
            return jsonify({
                "success": False,
                "message": "존재하지 않는 장애 기록입니다.",
            }), 404

        actions = get_response_actions(conn, incident_id)

        request_logs = get_incident_request_logs(conn, incident_id)

    return jsonify({
        "success": True,
        "incident": incident,
        "response_actions": actions,
        "request_logs": request_logs,
    })
from config import Config