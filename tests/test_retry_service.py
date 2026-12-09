import pytest

from datetime import datetime
from unittest.mock import Mock

from services.retry_service import (
    check_retry_allowed,
    retry_once,
)


# T01. 재시도 허용 및 차단 정책
@pytest.mark.parametrize(
    "error_code, expected",
    [
        ("timeout", True),
        ("offline", True),
        ("auth", False),
        ("schema_error", False),
        ("db_error", False),
        ("none", False),
    ],
)
def test_retry_policy(error_code, expected):

    result = check_retry_allowed(error_code)

    assert result["allowed"] is expected


# T02. API 요청 제한 대기 시간
@pytest.mark.parametrize(
    "now, allowed, remaining",
    [
        ("2026-12-09T01:00:30+00:00", False, 30),
        ("2026-12-09T01:01:00+00:00", True, 0),
    ],
)
def test_rate_limit_wait(now, allowed, remaining):

    result = check_retry_allowed(
        error_code="rate_limit",
        retry_after=60,
        completed_at="2026-12-09T01:00:00+00:00",
        now=datetime.fromisoformat(now),
    )

    assert result["allowed"] is allowed
    assert result["wait_seconds"] == remaining


# T03. 재시도 1회 실행
def test_retry_once():

    runner = Mock(
        return_value={
            "success": True,
            "error_code": "none",
        }
    )

    result = retry_once(
        error_code="timeout",
        runner=runner,
        attempt_no=1,
    )

    assert result["executed"] is True
    assert result["result"]["success"] is True

    runner.assert_called_once_with(attempt_no=2)


# T04. 재시도 차단 시 실행하지 않음
def test_blocked_retry():

    runner = Mock()

    result = retry_once(
        error_code="auth",
        runner=runner,
    )

    assert result["executed"] is False
    assert result["result"] is None

    runner.assert_not_called()