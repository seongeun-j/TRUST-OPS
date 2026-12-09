INCIDENT_POLICIES = {
    "timeout": {
        "failure_layer": "NETWORK",
        "severity": "MEDIUM",
        "description": "API response timeout",
    },

    "auth": {
        "failure_layer": "ACCESS",
        "severity": "HIGH",
        "description": "Authentication or access denied",
    },

    "rate_limit": {
        "failure_layer": "API",
        "severity": "MEDIUM",
        "description": "API request limit exceeded",
    },

    "offline": {
        "failure_layer": "NETWORK",
        "severity": "HIGH",
        "description": "Upstream service unavailable",
    },

    "schema_error": {
        "failure_layer": "DATA",
        "severity": "HIGH",
        "description": "Data validation or schema failure",
    },

    "db_error": {
        "failure_layer": "STORAGE",
        "severity": "HIGH",
        "description": "Database storage failure",
    },
}


def classify_incident(error_code):
    """
    오류 코드를 기반으로 장애 계층과 심각도를 분류한다.
    """

    if error_code == "none":
        return None

    if error_code not in INCIDENT_POLICIES:
        raise ValueError(
            "Unsupported incident error code"
        )

    return {
        "error_code": error_code,
        **INCIDENT_POLICIES[error_code],
    }