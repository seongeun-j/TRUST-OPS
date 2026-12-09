import pytest

from services.trust_status import determine_trust_status


# 1. 정상 상태 판단
@pytest.mark.parametrize(
    "has_last_good_reading, had_open_incident, expected",
    [
        (True, False, "TRUSTED"),
        (False, False, "TRUSTED"),
        (True, True, "RECOVERED"),
    ],
)
def test_successful_trust_status(
    has_last_good_reading,
    had_open_incident,
    expected,
):
    result = determine_trust_status(
        success=True,
        error_code="none",
        has_last_good_reading=has_last_good_reading,
        had_open_incident=had_open_incident,
    )

    assert result == expected


# 2. 기존 정상 데이터가 존재하는 장애 상황
@pytest.mark.parametrize(
    "error_code",
    [
        "timeout",
        "auth",
        "rate_limit",
        "offline",
        "db_error",
    ],
)
def test_degraded_status(error_code):

    result = determine_trust_status(
        success=False,
        error_code=error_code,
        has_last_good_reading=True,
    )

    assert result == "DEGRADED"


# 3. 기존 정상 데이터가 없는 장애 상황
@pytest.mark.parametrize(
    "error_code",
    [
        "timeout",
        "auth",
        "rate_limit",
        "offline",
        "db_error",
    ],
)
def test_unavailable_status(error_code):

    result = determine_trust_status(
        success=False,
        error_code=error_code,
        has_last_good_reading=False,
    )

    assert result == "UNAVAILABLE"


# 4. 데이터 검증 실패
@pytest.mark.parametrize(
    "has_last_good_reading",
    [True, False],
)
def test_invalid_status(has_last_good_reading):

    result = determine_trust_status(
        success=False,
        error_code="schema_error",
        has_last_good_reading=has_last_good_reading,
    )

    assert result == "INVALID"


# 5. 성공 여부와 오류 코드 불일치
@pytest.mark.parametrize(
    "success, error_code",
    [
        (True, "timeout"),
        (True, "schema_error"),
        (False, "none"),
        (False, "unknown"),
    ],
)
def test_invalid_status_combination(
    success,
    error_code,
):
    with pytest.raises(ValueError):
        determine_trust_status(
            success=success,
            error_code=error_code,
            has_last_good_reading=True,
        )