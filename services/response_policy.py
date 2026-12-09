RESPONSE_POLICIES = {
    "timeout": {
        "action": "RETRY",
        "retry_allowed": True,
        "message": "응답 시간 초과. 기존 데이터를 보존하고 재시도합니다.",
    },

    "auth": {
        "action": "BLOCK",
        "retry_allowed": False,
        "message": "인증 또는 접근 권한을 확인해야 합니다.",
    },

    "rate_limit": {
        "action": "WAIT",
        "retry_allowed": True,
        "message": "API 요청 제한으로 대기 시간이 필요합니다.",
    },

    "offline": {
        "action": "RETRY",
        "retry_allowed": True,
        "message": "외부 서비스 연결 상태를 확인하고 재시도합니다.",
    },

    "schema_error": {
        "action": "BLOCK",
        "retry_allowed": False,
        "message": "유효하지 않은 데이터를 차단하고 기존 데이터를 보존합니다.",
    },

    "db_error": {
        "action": "NOTIFY",
        "retry_allowed": False,
        "message": "DB 저장 장애가 발생했습니다. 저장 환경을 확인해야 합니다.",
    },
}


def get_response_policy(error_code):

    if error_code == "none":
        return None

    if error_code not in RESPONSE_POLICIES:
        raise ValueError("Unsupported response error code")

    return {
        "error_code": error_code,
        **RESPONSE_POLICIES[error_code],
    }