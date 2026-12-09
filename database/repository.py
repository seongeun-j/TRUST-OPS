# ========================================
# TRUST OPS - Database Repository
# ========================================


# 01. 가장 최근 정상 데이터 조회
def get_latest_reading(conn, signal_id):

    sql = """
        SELECT *
        FROM readings
        WHERE signal_id = ?
        ORDER BY record_date DESC
        LIMIT 1
    """

    row = conn.execute(sql, (signal_id,)).fetchone()

    return dict(row) if row is not None else None


# 02. 날짜별 정상 데이터 조회
def get_reading_by_date(conn, signal_id, record_date):

    sql = """
        SELECT *
        FROM readings
        WHERE signal_id = ?
          AND record_date = ?
    """

    row = conn.execute(
        sql,
        (signal_id, record_date)
    ).fetchone()

    return dict(row) if row is not None else None


# 03. 전체 데이터 이력 조회
def get_reading_history(conn, signal_id):

    sql = """
        SELECT *
        FROM readings
        WHERE signal_id = ?
        ORDER BY record_date ASC
    """

    rows = conn.execute(sql, (signal_id,)).fetchall()

    return [dict(row) for row in rows]


# 04. 저장된 데이터 개수 조회
def count_readings(conn, signal_id):

    sql = """
        SELECT COUNT(*)
        FROM readings
        WHERE signal_id = ?
    """

    row = conn.execute(sql, (signal_id,)).fetchone()

    return row[0]

# 05. 정상 데이터 저장
def insert_reading(conn, reading):

    sql = """
        INSERT INTO readings (
            signal_id,
            record_date,
            normalized_value,
            unit,
            source_name,
            source_url,
            source_time,
            fetched_at,
            record_timezone,
            first_fetched_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """

    cursor = conn.execute(
        sql,
        (
            reading["signal_id"],
            reading["record_date"],
            reading["normalized_value"],
            reading["unit"],
            reading["source_name"],
            reading["source_url"],
            reading["source_time"],
            reading["fetched_at"],
            reading["record_timezone"],
            reading["fetched_at"]
        )
    )

    return cursor.lastrowid

# 06. 정상 데이터 저장 및 동일 날짜 갱신
def upsert_reading(conn, reading):

    sql = """
        INSERT INTO readings (
            signal_id,
            record_date,
            normalized_value,
            unit,
            source_name,
            source_url,
            source_time,
            fetched_at,
            record_timezone,
            first_fetched_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

        ON CONFLICT (signal_id, record_date)

        DO UPDATE SET
            normalized_value = excluded.normalized_value,
            unit = excluded.unit,
            source_name = excluded.source_name,
            source_url = excluded.source_url,
            source_time = excluded.source_time,
            fetched_at = excluded.fetched_at,
            record_timezone = excluded.record_timezone

        RETURNING reading_id
    """

    cursor = conn.execute(
        sql,
        (
            reading["signal_id"],
            reading["record_date"],
            reading["normalized_value"],
            reading["unit"],
            reading["source_name"],
            reading["source_url"],
            reading["source_time"],
            reading["fetched_at"],
            reading["record_timezone"],
            reading["fetched_at"]
        )
    )

    return cursor.fetchone()[0]

# ==========================================
# System Status Repository
# ==========================================

def get_system_status(conn, signal_id):
    """
    특정 signal의 현재 시스템 상태를 조회한다.
    """

    row = conn.execute(
        """
        SELECT *
        FROM system_status
        WHERE signal_id = ?
        """,
        (signal_id,),
    ).fetchone()

    return dict(row) if row else None


def upsert_system_status(conn, status):
    """
    시스템 상태를 신규 저장하거나 갱신한다.
    """

    conn.execute(
        """
        INSERT INTO system_status (
            signal_id,
            last_reading_id,
            freshness,
            error_code,
            trust_status,
            last_attempt_at,
            updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)

        ON CONFLICT(signal_id)
        DO UPDATE SET
            last_reading_id = excluded.last_reading_id,
            freshness = excluded.freshness,
            error_code = excluded.error_code,
            trust_status = excluded.trust_status,
            last_attempt_at = excluded.last_attempt_at,
            updated_at = excluded.updated_at
        """,
        (
            status["signal_id"],
            status["last_reading_id"],
            status["freshness"],
            status["error_code"],
            status["trust_status"],
            status["last_attempt_at"],
            status["updated_at"],
        ),
    )

    return get_system_status(
        conn,
        status["signal_id"],
    )
    
# ==========================================
# Incident Repository
# ==========================================

def get_incident_by_id(conn, incident_id):
    """
    장애 ID를 기준으로 장애 정보를 조회한다.
    """

    row = conn.execute(
        """
        SELECT *
        FROM incidents
        WHERE incident_id = ?
        """,
        (incident_id,),
    ).fetchone()

    return dict(row) if row else None


def get_open_incident(conn, signal_id, error_code):
    """
    동일한 유형의 진행 중인 장애를 조회한다.
    """

    row = conn.execute(
        """
        SELECT *
        FROM incidents
        WHERE signal_id = ?
          AND error_code = ?
          AND status = 'OPEN'
        """,
        (signal_id, error_code),
    ).fetchone()

    return dict(row) if row else None


def insert_incident(conn, incident):
    """
    새로운 장애 이력을 등록한다.
    """

    cursor = conn.execute(
        """
        INSERT INTO incidents (
            signal_id,
            error_code,
            failure_layer,
            severity,
            status,
            detected_at,
            recovered_at,
            description
        )
        VALUES (?, ?, ?, ?, 'OPEN', ?, NULL, ?)
        """,
        (
            incident["signal_id"],
            incident["error_code"],
            incident["failure_layer"],
            incident["severity"],
            incident["detected_at"],
            incident["description"],
        ),
    )

    return get_incident_by_id(
        conn,
        cursor.lastrowid,
    )


def get_incidents(conn, signal_id):
    """
    특정 signal의 전체 장애 이력을 조회한다.
    """

    rows = conn.execute(
        """
        SELECT *
        FROM incidents
        WHERE signal_id = ?
        ORDER BY detected_at DESC, incident_id DESC
        """,
        (signal_id,),
    ).fetchall()

    return [dict(row) for row in rows]


def get_open_incidents(conn, signal_id):
    """
    현재 해결되지 않은 장애 목록을 조회한다.
    """

    rows = conn.execute(
        """
        SELECT *
        FROM incidents
        WHERE signal_id = ?
          AND status = 'OPEN'
        ORDER BY detected_at DESC, incident_id DESC
        """,
        (signal_id,),
    ).fetchall()

    return [dict(row) for row in rows]


def resolve_incident(conn, incident_id, recovered_at):
    """
    진행 중인 장애를 복구 완료 상태로 변경한다.
    """

    cursor = conn.execute(
        """
        UPDATE incidents
        SET status = 'RESOLVED',
            recovered_at = ?
        WHERE incident_id = ?
          AND status = 'OPEN'
        """,
        (recovered_at, incident_id),
    )

    if cursor.rowcount == 0:
        return None

    return get_incident_by_id(
        conn,
        incident_id,
    )
    
# ==========================================
# Request Log Repository
# ==========================================

def get_request_log_by_id(conn, request_id):
    """
    요청 ID를 기준으로 API 요청 기록을 조회한다.
    """

    row = conn.execute(
        """
        SELECT *
        FROM request_logs
        WHERE request_id = ?
        """,
        (request_id,),
    ).fetchone()

    return dict(row) if row else None


def insert_request_log(conn, request_log):
    """
    API 요청 결과를 저장한다.
    """

    cursor = conn.execute(
        """
        INSERT INTO request_logs (
            incident_id,
            signal_id,
            requested_at,
            completed_at,
            http_status,
            response_ms,
            result,
            error_code,
            attempt_no
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            request_log.get("incident_id"),
            request_log["signal_id"],
            request_log["requested_at"],
            request_log["completed_at"],
            request_log.get("http_status"),
            request_log["response_ms"],
            request_log["result"],
            request_log["error_code"],
            request_log.get("attempt_no", 1),
        ),
    )

    return get_request_log_by_id(
        conn,
        cursor.lastrowid,
    )


def get_request_logs(conn, signal_id, limit=100):
    """
    특정 signal의 최근 API 요청 기록을 조회한다.
    """

    if type(limit) is not int or not 1 <= limit <= 1000:
        raise ValueError(
            "Limit must be an integer between 1 and 1000"
        )

    rows = conn.execute(
        """
        SELECT *
        FROM request_logs
        WHERE signal_id = ?
        ORDER BY requested_at DESC, request_id DESC
        LIMIT ?
        """,
        (signal_id, limit),
    ).fetchall()

    return [dict(row) for row in rows]


def get_incident_request_logs(conn, incident_id):
    """
    특정 장애와 관련된 API 요청 기록을 조회한다.
    """

    rows = conn.execute(
        """
        SELECT *
        FROM request_logs
        WHERE incident_id = ?
        ORDER BY requested_at ASC, request_id ASC
        """,
        (incident_id,),
    ).fetchall()

    return [dict(row) for row in rows]

# 장애 대응 이력 저장
def insert_response_action(conn, action):

    cursor = conn.execute(
        """
        INSERT INTO response_actions (
            incident_id,
            action_type,
            action_result,
            executed_at,
            description
        )
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            action["incident_id"],
            action["action_type"],
            action["action_result"],
            action["executed_at"],
            action["description"],
        ),
    )

    return cursor.lastrowid


# 장애별 대응 이력 조회
def get_response_actions(conn, incident_id):

    rows = conn.execute(
        """
        SELECT *
        FROM response_actions
        WHERE incident_id = ?
        ORDER BY executed_at ASC, action_id ASC
        """,
        (incident_id,),
    ).fetchall()

    return [dict(row) for row in rows]