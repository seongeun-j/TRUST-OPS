from database.repository import (
    insert_response_action,
    get_response_actions,
)


def record_response_action(
    conn,
    incident_id,
    action_type,
    action_result,
    executed_at,
    description,
):

    action = {
        "incident_id": incident_id,
        "action_type": action_type,
        "action_result": action_result,
        "executed_at": executed_at,
        "description": description,
    }

    action_id = insert_response_action(
        conn,
        action,
    )

    return {
        "action_id": action_id,
        **action,
    }


def get_response_history(conn, incident_id):

    return get_response_actions(
        conn,
        incident_id,
    )