TRUST_STATUSES = frozenset({
    "TRUSTED",
    "DEGRADED",
    "INVALID",
    "RECOVERED",
    "UNAVAILABLE",
})


def determine_trust_status(
    success,
    error_code,
    has_last_good_reading,
    had_open_incident=False,
):
    """
    현재 처리 결과와 이전 운영 상태를 기반으로
    데이터 신뢰 상태를 판단한다.
    """

    # 1. 정상 처리
    if success:
        if error_code != "none":
            raise ValueError(
                "Successful result must have error_code 'none'"
            )

        if had_open_incident:
            return "RECOVERED"

        return "TRUSTED"

    # 2. 실패 결과 검증
    if error_code not in {
        "timeout",
        "auth",
        "rate_limit",
        "offline",
        "schema_error",
        "db_error",
    }:
        raise ValueError(
            "Unsupported failure error code"
        )

    # 3. 데이터 검증 실패
    if error_code == "schema_error":
        return "INVALID"

    # 4. 사용 가능한 정상 데이터 없음
    if not has_last_good_reading:
        return "UNAVAILABLE"

    # 5. 기존 정상 데이터 유지
    return "DEGRADED"