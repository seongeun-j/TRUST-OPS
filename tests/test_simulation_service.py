import pytest

from config import Config

from database.lab_storage import create_lab_id
from services.fixture_loader import load_fixture
from services.simulation_service import (
    run_simulation,
    reset_simulation,
    retry_simulation,
)


@pytest.fixture
def lab_id(tmp_path, monkeypatch):

    monkeypatch.setattr(
        Config,
        "LAB_DIR",
        tmp_path / "labs",
    )

    return create_lab_id()


def assert_expected(result, fixture_name):

    expected = load_fixture(fixture_name)["expected"]

    for key in (
        "freshness",
        "error_code",
        "row_count",
        "stored_value",
        "delta",
        "record_date",
    ):
        if key in expected:
            assert result[key] == expected[key], key


# T01. 동일 날짜 갱신 및 다음 날짜 저장
def test_normal_scenario(lab_id):

    reset_simulation(lab_id)

    for name in (
        "normal-d1-a",
        "normal-d1-b",
        "normal-d2",
    ):
        result = run_simulation(lab_id, name)
        assert_expected(result, name)


# T02. 5가지 장애 및 정상 데이터 보존
@pytest.mark.parametrize(
    "fixture_name",
    [
        "timeout",
        "auth-401",
        "rate-429",
        "offline",
        "schema-break",
    ],
)
def test_failure_scenario(lab_id, fixture_name):

    reset_simulation(lab_id)

    run_simulation(lab_id, "normal-d1-a")

    before = run_simulation(
        lab_id,
        "normal-d1-b",
    )

    after = run_simulation(
        lab_id,
        fixture_name,
    )

    assert_expected(after, fixture_name)

    assert after["latest"] == before["latest"]


# T03. 재시도 및 정상 복구
def test_recovery_scenario(lab_id):

    reset_simulation(lab_id)

    run_simulation(lab_id, "normal-d1-a")
    run_simulation(lab_id, "normal-d1-b")
    run_simulation(lab_id, "timeout")

    retry = retry_simulation(lab_id)

    assert retry["executed"] is True

    result = retry["result"]

    assert_expected(result, "recover-d2")

    assert result["trust_status"] == "RECOVERED"

    assert (
        result["operations"]["request_log"]["attempt_no"]
        == 2
    )


# T04. LAB 초기화
def test_reset_simulation(lab_id):

    run_simulation(lab_id, "normal-d1-a")

    result = reset_simulation(lab_id)

    assert result["row_count"] == 0
    assert result["stored_value"] is None
    assert result["delta"] is None

    result = run_simulation(lab_id, "normal-d1-a")

    assert_expected(result, "normal-d1-a")


# T05. LAB 간 데이터 격리
def test_lab_isolation(lab_id):

    another_lab = create_lab_id()

    run_simulation(lab_id, "normal-d1-a")
    run_simulation(lab_id, "normal-d1-b")

    reset_simulation(another_lab)

    result = run_simulation(
        another_lab,
        "normal-d1-a",
    )

    assert result["stored_value"] == 100
    assert result["row_count"] == 1

    reset_simulation(another_lab)

    original = run_simulation(
        lab_id,
        "normal-d2",
    )

    assert original["row_count"] == 2
    assert original["delta"] == 15