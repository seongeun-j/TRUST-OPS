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