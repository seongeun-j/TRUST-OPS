-- ========================================
-- TRUST OPS Database Schema
-- ========================================

-- 01. 정상 데이터 저장 테이블

CREATE TABLE IF NOT EXISTS readings (

    reading_id INTEGER PRIMARY KEY,

    signal_id TEXT NOT NULL,

    record_date TEXT NOT NULL,

    normalized_value REAL NOT NULL,

    unit TEXT NOT NULL,

    source_name TEXT NOT NULL,

    source_url TEXT NOT NULL,

    source_time TEXT,

    fetched_at TEXT NOT NULL,

    record_timezone TEXT NOT NULL,

    first_fetched_at TEXT NOT NULL,

    UNIQUE (signal_id, record_date)

);

-- 02. 현재 시스템 상태 관리 테이블

CREATE TABLE IF NOT EXISTS system_status (

    signal_id TEXT PRIMARY KEY,

    last_reading_id INTEGER,

    freshness TEXT,

    error_code TEXT,

    trust_status TEXT NOT NULL DEFAULT 'UNAVAILABLE',

    last_attempt_at TEXT,

    updated_at TEXT NOT NULL,

    FOREIGN KEY (last_reading_id)
        REFERENCES readings(reading_id),

    CHECK (
        trust_status IN (
            'TRUSTED',
            'DEGRADED',
            'INVALID',
            'RECOVERED',
            'UNAVAILABLE'
        )
    ),

    CHECK (
        (freshness IS NULL AND error_code IS NULL)

        OR

        (freshness IS NOT NULL
            AND error_code IS NOT NULL
            AND (
                (freshness = 'fresh' AND error_code = 'none')

                OR

                (freshness = 'stale' AND error_code IN (
                    'timeout',
                    'auth',
                    'rate_limit',
                    'offline',
                    'schema_error'
                ))
            )
        )
    )

);

-- 03. 장애 발생 및 복구 이력 테이블

CREATE TABLE IF NOT EXISTS incidents (

    incident_id INTEGER PRIMARY KEY,

    signal_id TEXT NOT NULL,

    error_code TEXT NOT NULL,

    failure_layer TEXT NOT NULL,

    severity TEXT NOT NULL,

    status TEXT NOT NULL DEFAULT 'OPEN',

    detected_at TEXT NOT NULL,

    recovered_at TEXT,

    description TEXT NOT NULL,

    CHECK (
        error_code IN (
            'timeout',
            'auth',
            'rate_limit',
            'offline',
            'schema_error',
            'db_error'
        )
    ),

    CHECK (
        failure_layer IN (
            'NETWORK',
            'ACCESS',
            'API',
            'DATA',
            'STORAGE',
            'APPLICATION'
        )
    ),

    CHECK (
        severity IN (
            'LOW',
            'MEDIUM',
            'HIGH'
        )
    ),

    CHECK (
        status IN (
            'OPEN',
            'RESOLVED'
        )
    ),

    CHECK (
        (status = 'OPEN' AND recovered_at IS NULL)
        OR
        (status = 'RESOLVED' AND recovered_at IS NOT NULL)
    )

);

-- 동일 수집 대상의 동일 유형 미해결 장애 중복 방지

CREATE UNIQUE INDEX IF NOT EXISTS idx_open_incident
ON incidents (signal_id, error_code)
WHERE status = 'OPEN';

-- 04. API 요청 및 응답 이력 테이블

CREATE TABLE IF NOT EXISTS request_logs (

    request_id INTEGER PRIMARY KEY,

    incident_id INTEGER,

    signal_id TEXT NOT NULL,

    requested_at TEXT NOT NULL,

    completed_at TEXT NOT NULL,

    http_status INTEGER,

    response_ms REAL NOT NULL,

    result TEXT NOT NULL,

    error_code TEXT NOT NULL DEFAULT 'none',

    attempt_no INTEGER NOT NULL DEFAULT 1,

    FOREIGN KEY (incident_id)
        REFERENCES incidents(incident_id),

    CHECK (response_ms >= 0),

    CHECK (attempt_no >= 1),

    CHECK (
        http_status IS NULL
        OR http_status BETWEEN 100 AND 599
    ),

    CHECK (
        (result = 'SUCCESS' AND error_code = 'none')

        OR

        (result = 'FAILURE' AND error_code IN (
            'timeout',
            'auth',
            'rate_limit',
            'offline',
            'schema_error'
        ))
    )

);

-- 수집 대상별 요청 이력 조회용 인덱스

CREATE INDEX IF NOT EXISTS idx_request_logs_signal_time
ON request_logs (signal_id, requested_at);

-- 05. 장애 대응 작업 이력 테이블

CREATE TABLE IF NOT EXISTS response_actions (

    action_id INTEGER PRIMARY KEY,

    incident_id INTEGER NOT NULL,

    action_type TEXT NOT NULL,

    action_result TEXT NOT NULL,

    executed_at TEXT NOT NULL,

    description TEXT NOT NULL,

    FOREIGN KEY (incident_id)
        REFERENCES incidents(incident_id),

    CHECK (
        action_type IN (
            'DETECT',
            'PRESERVE',
            'RETRY',
            'WAIT',
            'BLOCK',
            'NOTIFY',
            'RECOVER'
        )
    ),

    CHECK (
        action_result IN (
            'SUCCESS',
            'FAILURE',
            'PENDING',
            'SKIPPED'
        )
    )

);

-- 장애별 대응 이력 조회용 인덱스

CREATE INDEX IF NOT EXISTS idx_response_actions_incident
ON response_actions (incident_id, executed_at);