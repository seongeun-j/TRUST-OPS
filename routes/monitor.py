from contextlib import closing

from flask import Blueprint, jsonify

from config import Config
from database.connection import get_connection
from database.repository import (
    get_incidents,
    get_request_logs,
    get_response_actions,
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