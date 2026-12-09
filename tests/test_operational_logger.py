import json
import logging
import sqlite3
import pytest

from unittest.mock import patch

from config import Config

from services.operational_logger import (
    record_database_failure,
)


@pytest.fixture
def log_dir(tmp_path, monkeypatch):

    logger = logging.getLogger("trust_ops.operations")

    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
        handler.close()

    monkeypatch.setattr(Config, "LOG_DIR", tmp_path)

    yield tmp_path

    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
        handler.close()


# T01. DB 장애 발생 시 파일 로그 저장
def test_database_failure_log(log_dir):

    record_database_failure(
        signal_id="test-signal",
        stage="storage",
        error=sqlite3.OperationalError(
            "Synthetic database failure"
        ),
    )

    path = log_dir / "operations.log"

    assert path.exists()

    event = json.loads(
        path.read_text(encoding="utf-8").strip()
    )

    assert event["event_type"] == "DATABASE_FAILURE"
    assert event["error_code"] == "db_error"
    assert event["failure_layer"] == "STORAGE"
    assert event["severity"] == "HIGH"
    assert event["signal_id"] == "test-signal"

    # 원본 예외 메시지는 기록하지 않음
    assert "Synthetic database failure" not in (
        path.read_text(encoding="utf-8")
    )


# T02. 파일 기록 실패 시 대체 로그 출력
def test_emergency_log_fallback(log_dir, caplog):

    with patch(
        "services.operational_logger.SafeRotatingFileHandler.shouldRollover",
        side_effect=OSError("Synthetic write failure"),
    ):

        with caplog.at_level(
            logging.ERROR,
            logger="trust_ops.emergency",
        ):

            record_database_failure(
                signal_id="test-signal",
                stage="storage",
                error=sqlite3.OperationalError(
                    "Synthetic database failure"
                ),
            )

    assert any(
        record.name == "trust_ops.emergency"
        and "DATABASE_FAILURE" in record.getMessage()
        for record in caplog.records
    )