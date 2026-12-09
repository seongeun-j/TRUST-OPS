from datetime import datetime, timezone

from services.response_policy import get_response_policy


def check_retry_allowed(
    error_code,
    retry_after=None,
    completed_at=None,
    now=None,
):

    policy = get_response_policy(error_code)

    if policy is None:
        return {
            "allowed": False,
            "reason": "재시도할 장애가 없습니다.",
            "wait_seconds": 0,
        }

    if not policy["retry_allowed"]:
        return {
            "allowed": False,
            "reason": policy["message"],
            "wait_seconds": 0,
        }

    # API 요청 제한 처리
    if error_code == "rate_limit":

        try:
            wait_seconds = max(
                0,
                int(retry_after),
            )
        except (TypeError, ValueError):
            wait_seconds = 60

        if completed_at is None:
            return {
                "allowed": False,
                "reason": "요청 제한 대기 시간이 필요합니다.",
                "wait_seconds": wait_seconds,
            }

        completed = datetime.fromisoformat(
            completed_at
        )

        current = now or datetime.now(timezone.utc)

        elapsed = max(
            0,
            (current - completed).total_seconds(),
        )

        remaining = max(
            0,
            wait_seconds - int(elapsed),
        )

        if remaining > 0:
            return {
                "allowed": False,
                "reason": "API 요청 제한 대기 중입니다.",
                "wait_seconds": remaining,
            }

    return {
        "allowed": True,
        "reason": "재시도 가능합니다.",
        "wait_seconds": 0,
    }


def retry_once(
    error_code,
    runner,
    retry_after=None,
    completed_at=None,
    attempt_no=1,
    now=None,
):

    decision = check_retry_allowed(
        error_code=error_code,
        retry_after=retry_after,
        completed_at=completed_at,
        now=now,
    )

    if not decision["allowed"]:
        return {
            "executed": False,
            "decision": decision,
            "result": None,
        }

    result = runner(
        attempt_no=attempt_no + 1
    )

    return {
        "executed": True,
        "decision": decision,
        "result": result,
    }