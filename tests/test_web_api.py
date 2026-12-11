import pytest

from app import create_app
from config import Config
from database.initialize import initialize_live_database


@pytest.fixture
def client(tmp_path, monkeypatch):

    monkeypatch.setattr(
        Config, "LIVE_DB_PATH", tmp_path / "live.db"
    )

    monkeypatch.setattr(
        Config, "LAB_DIR", tmp_path / "labs"
    )

    initialize_live_database()

    app = create_app()

    app.config.update(
        TESTING=True,
        SECRET_KEY="test-only-secret",
        SESSION_COOKIE_SECURE=False,
    )

    return app.test_client()


# T01. LIVE 및 운영 관제 API
@pytest.mark.parametrize(
    "path",
    [
        "/api/live/current",
        "/api/live/history",
        "/api/monitor/metrics",
        "/api/monitor/incidents",
        "/api/monitor/events",
    ],
)
def test_read_api(client, path):

    response = client.get(path)

    assert response.status_code == 200
    assert response.is_json


# T02. LAB 초기화
def test_lab_reset(client):

    response = client.post("/api/simulation/reset")

    assert response.status_code == 200
    assert response.get_json()["row_count"] == 0


# T03. 잘못된 Fixture 차단
@pytest.mark.parametrize(
    "payload",
    [
        {"fixture_name": "invalid"},
        {"fixture_name": "../live"},
        {},
        [],
    ],
)
def test_invalid_fixture(client, payload):

    response = client.post(
        "/api/simulation/run",
        json=payload,
    )

    assert response.status_code == 400


# T04. 정상 저장 및 장애 복구
def test_lab_recovery(client):

    client.post("/api/simulation/reset")

    for name in [
        "normal-d1-a",
        "normal-d1-b",
        "timeout",
    ]:

        response = client.post(
            "/api/simulation/run",
            json={"fixture_name": name},
        )

        assert response.status_code == 200

    before = response.get_json()

    assert before["freshness"] == "stale"
    assert before["stored_value"] == 105
    assert before["row_count"] == 1

    response = client.post("/api/simulation/retry")

    assert response.status_code == 200

    data = response.get_json()

    assert data["executed"] is True

    result = data["result"]

    assert result["freshness"] == "fresh"
    assert result["error_code"] == "none"
    assert result["stored_value"] == 120
    assert result["row_count"] == 2
    assert result["delta"] == 15


# T05. 사용자별 LAB 격리
def test_session_isolation(client):

    another = client.application.test_client()

    client.post("/api/simulation/reset")

    first = client.post(
        "/api/simulation/run",
        json={"fixture_name": "normal-d1-a"},
    ).get_json()

    second = another.post(
        "/api/simulation/reset"
    ).get_json()

    assert first["lab_id"] != second["lab_id"]
    assert second["row_count"] == 0

    result = client.post(
        "/api/simulation/run",
        json={"fixture_name": "normal-d1-b"},
    ).get_json()

    assert result["row_count"] == 1
    assert result["stored_value"] == 105


# T06. LAB 실행 시 LIVE 데이터 보호
def test_live_isolation(client):

    before = client.get(
        "/api/live/history"
    ).get_json()

    client.post("/api/simulation/reset")

    client.post(
        "/api/simulation/run",
        json={"fixture_name": "normal-d1-a"},
    )

    after = client.get(
        "/api/live/history"
    ).get_json()

    assert before == after

# T07. 웹 페이지 정상 접근
@pytest.mark.parametrize(
    "path, expected",
    [
        ("/", "Overview"),
        ("/incidents", "Incident"),
        ("/records", "Data History"),
        ("/simulation", "Simulation LAB"),
    ],
)
def test_web_pages(client, path, expected):

    response = client.get(path)

    assert response.status_code == 200
    assert response.mimetype == "text/html"
    assert expected in response.get_data(as_text=True)


# 장애 상세 API 검증용 임시 데이터
@pytest.fixture
def sample_incident(client):

    from database.connection import transaction

    timestamp = "2026-12-11T00:00:00+00:00"

    with transaction() as conn:

        cursor = conn.execute(
            """
            INSERT INTO incidents (
                signal_id,
                error_code,
                failure_layer,
                severity,
                status,
                detected_at,
                description
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                Config.SIGNAL_ID,
                "timeout",
                "NETWORK",
                "MEDIUM",
                "OPEN",
                timestamp,
                "Test incident",
            ),
        )

        incident_id = cursor.lastrowid

        conn.execute(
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
                incident_id,
                "DETECT",
                "SUCCESS",
                timestamp,
                "Test detection",
            ),
        )

        conn.execute(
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
                incident_id,
                Config.SIGNAL_ID,
                timestamp,
                timestamp,
                None,
                1500,
                "FAILURE",
                "timeout",
                1,
            ),
        )

    return incident_id


# T08. 장애 상세 및 대응 기록 조회
def test_incident_detail(client, sample_incident):

    response = client.get(
        f"/api/monitor/incidents/{sample_incident}"
    )

    assert response.status_code == 200

    data = response.get_json()

    assert data["success"] is True
    assert data["incident"]["incident_id"] == sample_incident
    assert data["incident"]["error_code"] == "timeout"

    assert len(data["response_actions"]) == 1
    assert data["response_actions"][0]["action_type"] == "DETECT"

    assert len(data["request_logs"]) == 1
    assert data["request_logs"][0]["result"] == "FAILURE"


# T09. 존재하지 않는 장애 조회 차단
def test_incident_not_found(client):

    response = client.get(
        "/api/monitor/incidents/999999"
    )

    assert response.status_code == 404
    assert response.get_json()["success"] is False


# T10. 다른 Signal 장애 조회 차단
def test_other_signal_incident(client, sample_incident):

    from database.connection import transaction

    with transaction() as conn:

        conn.execute(
            """
            UPDATE incidents
            SET signal_id = ?
            WHERE incident_id = ?
            """,
            ("other-signal", sample_incident),
        )

    response = client.get(
        f"/api/monitor/incidents/{sample_incident}"
    )

    assert response.status_code == 404
    assert response.get_json()["success"] is False


# T11. LAB 장애 처리 시 LIVE 데이터 보호
@pytest.mark.parametrize(
    "fixture_name, expected_error",
    [
        ("offline", "offline"),
        ("schema-break", "schema_error"),
    ],
)
def test_lab_failure_preservation(
    client, fixture_name, expected_error
):

    live_paths = [
        "/api/live/current",
        "/api/live/history",
        "/api/monitor/metrics",
        "/api/monitor/incidents",
        "/api/monitor/events",
    ]

    before = {
        path: client.get(path).get_json()
        for path in live_paths
    }

    client.post("/api/simulation/reset")

    for name in ["normal-d1-a", "normal-d1-b"]:

        response = client.post(
            "/api/simulation/run",
            json={"fixture_name": name},
        )

        assert response.status_code == 200

    response = client.post(
        "/api/simulation/run",
        json={"fixture_name": fixture_name},
    )

    assert response.status_code == 200

    data = response.get_json()

    assert data["success"] is False
    assert data["freshness"] == "stale"
    assert data["error_code"] == expected_error
    assert data["stored_value"] == 105
    assert data["row_count"] == 1

    after = {
        path: client.get(path).get_json()
        for path in live_paths
    }

    assert before == after