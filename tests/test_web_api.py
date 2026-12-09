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