import pytest

from services.incident_policy import classify_incident


# 1. 장애 유형별 분류 및 심각도 검증
@pytest.mark.parametrize(
    "error_code, expected_layer, expected_severity",
    [
        ("timeout", "NETWORK", "MEDIUM"),
        ("auth", "ACCESS", "HIGH"),
        ("rate_limit", "API", "MEDIUM"),
        ("offline", "NETWORK", "HIGH"),
        ("schema_error", "DATA", "HIGH"),
        ("db_error", "STORAGE", "HIGH"),
    ],
)
def test_classify_incident(
    error_code,
    expected_layer,
    expected_severity,
):
    result = classify_incident(error_code)

    assert result["error_code"] == error_code
    assert result["failure_layer"] == expected_layer
    assert result["severity"] == expected_severity

    assert isinstance(result["description"], str)
    assert result["description"].strip()


# 2. 정상 상태는 장애로 분류하지 않음
def test_no_incident():
    result = classify_incident("none")

    assert result is None


# 3. 지원하지 않는 장애 코드 거부
@pytest.mark.parametrize(
    "error_code",
    [
        "unknown",
        "",
        None,
        "TIMEOUT",
        "sql_error",
    ],
)
def test_unsupported_incident_code(error_code):
    with pytest.raises(ValueError):
        classify_incident(error_code)