import pytest

from database.initialize import initialize_database
from services.storage import save_validated_reading
from services.comparison import compare_latest_readings


@pytest.fixture
def db_path(tmp_path):
    path = tmp_path / "test_comparison.db"
    initialize_database(path)
    return path


def make_reading(
    value,
    date="2026-12-09",
    unit="건",
    signal_id="test-signal",
):
    return {
        "signal_id": signal_id,
        "normalized_value": value,
        "unit": unit,
        "source_name": "Synthetic Test",
        "source_url": "https://example.com/test",
        "source_time": None,
        "fetched_at": f"{date}T00:00:00+00:00",
        "record_timezone": "Asia/Seoul",
        "record_date": date,
    }


# 1. 저장 데이터 없음
def test_no_readings(db_path):

    result = compare_latest_readings(
        "test-signal", db_path
    )

    assert result["comparison_status"] == "insufficient"
    assert result["current"] is None
    assert result["previous"] is None
    assert result["delta"] is None


# 2. 저장 데이터 1개
def test_single_reading(db_path):

    save_validated_reading(
        make_reading(105), db_path
    )

    result = compare_latest_readings(
        "test-signal", db_path
    )

    assert result["comparison_status"] == "insufficient"
    assert result["current"]["normalized_value"] == 105
    assert result["previous"] is None
    assert result["delta"] is None


# 3~5. 증가, 감소, 동일
@pytest.mark.parametrize(
    "previous, current, delta, direction",
    [
        (105, 120, 15, "increase"),
        (120, 105, -15, "decrease"),
        (105, 105, 0, "unchanged"),
    ],
)
def test_delta_calculation(
    db_path,
    previous,
    current,
    delta,
    direction,
):

    save_validated_reading(
        make_reading(previous, "2026-12-09"),
        db_path,
    )

    save_validated_reading(
        make_reading(current, "2026-12-10"),
        db_path,
    )

    result = compare_latest_readings(
        "test-signal", db_path
    )

    assert result["comparison_status"] == "comparable"
    assert result["delta"] == delta
    assert result["magnitude"] == abs(delta)
    assert result["direction"] == direction
    assert result["unit"] == "건"

    assert result["previous"]["normalized_value"] == previous
    assert result["current"]["normalized_value"] == current


# 6. 단위 불일치
def test_unit_mismatch(db_path):

    save_validated_reading(
        make_reading(105, "2026-12-09", "건"),
        db_path,
    )

    save_validated_reading(
        make_reading(120, "2026-12-10", "점"),
        db_path,
    )

    result = compare_latest_readings(
        "test-signal", db_path
    )

    assert result["comparison_status"] == "unit_mismatch"
    assert result["delta"] is None
    assert result["direction"] is None


# 7. 서로 다른 데이터 식별자 분리
def test_signal_isolation(db_path):

    save_validated_reading(
        make_reading(105, "2026-12-09"),
        db_path,
    )

    save_validated_reading(
        make_reading(120, "2026-12-10"),
        db_path,
    )

    save_validated_reading(
        make_reading(
            999,
            "2026-12-11",
            signal_id="other-signal",
        ),
        db_path,
    )

    result = compare_latest_readings(
        "test-signal", db_path
    )

    assert result["comparison_status"] == "comparable"
    assert result["current"]["normalized_value"] == 120
    assert result["previous"]["normalized_value"] == 105
    assert result["delta"] == 15