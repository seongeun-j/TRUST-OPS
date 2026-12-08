import pytest

from config import Config

from services.validator import (
    validate_cisa_raw,
    validate_normalized_reading,
    validate_reading_status,
    DataValidationError
)


# 정상 정규화 데이터
@pytest.fixture
def valid_reading():

    return {
        "signal_id": Config.SIGNAL_ID,
        "normalized_value": 2,
        "unit": Config.SOURCE_UNIT,
        "source_name": Config.SOURCE_NAME,
        "source_url": Config.CISA_KEV_URL,
        "source_time": "2026-12-07T17:52:49Z",
        "fetched_at": "2026-12-08T06:00:00+00:00",
        "record_timezone": "Asia/Seoul",
        "record_date": "2026-12-08"
    }


# ========================================
# 1. CISA 원본 데이터 검증
# ========================================


# 정상 데이터
@pytest.mark.parametrize(
    "raw_data",
    [
        {"count": 2, "vulnerabilities": [{}, {}]},
        {"count": 0, "vulnerabilities": []}
    ]
)
def test_valid_raw_data(raw_data):

    assert validate_cisa_raw(raw_data) is True


# 비정상 데이터
@pytest.mark.parametrize(
    "raw_data",
    [
        None,
        [],
        {},
        {"count": 2},
        {"vulnerabilities": []},
        {"count": "2", "vulnerabilities": []},
        {"count": 2.5, "vulnerabilities": []},
        {"count": True, "vulnerabilities": []},
        {"count": None, "vulnerabilities": []},
        {"count": -1, "vulnerabilities": []},
        {"count": 2, "vulnerabilities": {}},
        {"count": 2, "vulnerabilities": "invalid"},
        {"count": 3, "vulnerabilities": [{}, {}]}
    ]
)
def test_invalid_raw_data(raw_data):

    with pytest.raises(DataValidationError):

        validate_cisa_raw(raw_data)


# ========================================
# 2. 정규화 데이터 공식 Schema 검증
# ========================================


# 정상 정규화 데이터
def test_valid_normalized_reading(valid_reading):

    assert validate_normalized_reading(
        valid_reading
    ) is True


# 출처 시간 null 허용
def test_nullable_source_time(valid_reading):

    valid_reading["source_time"] = None

    assert validate_normalized_reading(
        valid_reading
    ) is True


# 공통 Schema에서 소수 허용
def test_decimal_normalized_value(valid_reading):

    valid_reading["normalized_value"] = 2.5

    assert validate_normalized_reading(
        valid_reading
    ) is True


# 필수 필드 누락
@pytest.mark.parametrize(
    "field",
    [
        "signal_id",
        "normalized_value",
        "unit",
        "source_name",
        "source_url",
        "source_time",
        "fetched_at",
        "record_timezone",
        "record_date"
    ]
)
def test_missing_required_field(
    valid_reading,
    field
):

    del valid_reading[field]

    with pytest.raises(DataValidationError):

        validate_normalized_reading(valid_reading)


# 불필요한 추가 필드 차단
def test_additional_property(valid_reading):

    valid_reading["unexpected_field"] = "invalid"

    with pytest.raises(DataValidationError):

        validate_normalized_reading(valid_reading)


# 비정상 필드 검증
@pytest.mark.parametrize(
    "field, invalid_value",
    [
        ("signal_id", "INVALID SIGNAL"),
        ("normalized_value", "2"),
        ("normalized_value", True),
        ("normalized_value", None),
        ("unit", ""),
        ("source_name", ""),
        ("source_url", "http://example.com"),
        ("source_url", "invalid-url"),
        ("source_time", "invalid-date"),
        ("source_time", "2026-02-30T10:00:00Z"),
        ("fetched_at", "invalid-date"),
        ("fetched_at", "2026-12-08T06:00:00"),
        ("record_timezone", "UTC"),
        ("record_date", "2026/12/08")
    ]
)
def test_invalid_normalized_field(
    valid_reading,
    field,
    invalid_value
):

    valid_reading[field] = invalid_value

    with pytest.raises(DataValidationError):

        validate_normalized_reading(valid_reading)


# ========================================
# 3. 숫자 및 날짜 일관성 검증
# ========================================


# NaN 및 무한대 차단
@pytest.mark.parametrize(
    "invalid_value",
    [
        float("nan"),
        float("inf"),
        float("-inf")
    ]
)
def test_non_finite_value(
    valid_reading,
    invalid_value
):

    valid_reading["normalized_value"] = invalid_value

    with pytest.raises(
        DataValidationError,
        match="Normalized value must be finite"
    ):

        validate_normalized_reading(valid_reading)


# KST 기록 날짜 불일치
def test_record_date_mismatch(valid_reading):

    valid_reading["record_date"] = "2026-12-09"

    with pytest.raises(
        DataValidationError,
        match="Record date does not match KST fetched date"
    ):

        validate_normalized_reading(valid_reading)


# ========================================
# 4. 상태 데이터 검증
# ========================================


# 정상 상태 조합
@pytest.mark.parametrize(
    "freshness, error_code",
    [
        ("fresh", "none"),
        ("stale", "timeout"),
        ("stale", "auth"),
        ("stale", "rate_limit"),
        ("stale", "offline"),
        ("stale", "schema_error")
    ]
)
def test_valid_reading_status(
    freshness,
    error_code
):

    status = {
        "freshness": freshness,
        "error_code": error_code
    }

    assert validate_reading_status(status) is True


# 비정상 상태 조합
@pytest.mark.parametrize(
    "status",
    [
        {"freshness": "fresh", "error_code": "timeout"},
        {"freshness": "stale", "error_code": "none"},
        {"freshness": "unknown", "error_code": "none"},
        {"freshness": "stale", "error_code": "unknown"},
        {"freshness": "fresh"},
        {"error_code": "none"},
        {},
        {
            "freshness": "fresh",
            "error_code": "none",
            "extra": True
        }
    ]
)
def test_invalid_reading_status(status):

    with pytest.raises(DataValidationError):

        validate_reading_status(status)