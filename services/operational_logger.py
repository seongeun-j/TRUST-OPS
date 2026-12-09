import json
import logging

from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler

from config import Config
class SafeRotatingFileHandler(RotatingFileHandler):

    def handleError(self, record):
        raise OSError("Operational log write failed")

def get_operational_logger():
    """
    DB와 독립적인 운영 로그 기록기를 구성한다.
    """

    logger = logging.getLogger("trust_ops.operations")
    logger.setLevel(logging.INFO)
    logger.propagate = False

    # 중복 로그 핸들러 생성 방지
    # 전용 파일 로그 핸들러 중복 생성 방지
    if not any(
        isinstance(handler, SafeRotatingFileHandler)
        for handler in logger.handlers
    ):

        Config.LOG_DIR.mkdir(
            parents=True,
            exist_ok=True,
        )

        handler = SafeRotatingFileHandler(
            Config.LOG_DIR / "operations.log",
            maxBytes=1024 * 1024,
            backupCount=3,
            encoding="utf-8",
        )

        handler.setFormatter(
            logging.Formatter("%(message)s")
        )

        logger.addHandler(handler)

    return logger


def record_database_failure(
    signal_id,
    stage,
    error,
    processed=None,
):
    """
    DB 저장 장애를 파일 기반 운영 로그에 기록한다.
    """

    processed = processed or {}
    collection = processed.get("collection", {})

    event = {
        "timestamp": datetime.now(
            timezone.utc
        ).isoformat(),

        "level": "ERROR",
        "event_type": "DATABASE_FAILURE",
        "signal_id": signal_id,
        "stage": stage,
        "error_code": "db_error",
        "failure_layer": "STORAGE",
        "severity": "HIGH",
        "exception_type": type(error).__name__,
        "processing_success": processed.get("success"),
        "processing_error_code": processed.get("error_code"),
        "http_status": collection.get("http_status"),
        "response_ms": collection.get("response_ms"),
    }

    try:

        logger = get_operational_logger()

        logger.error(
            json.dumps(
                event,
                ensure_ascii=False,
            )
        )

    except (OSError, ValueError):

        # 파일 로그 생성 실패 시 표준 오류 출력
        logging.getLogger(
            "trust_ops.emergency"
        ).error(
            json.dumps(
                event,
                ensure_ascii=False,
            )
        )