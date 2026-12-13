import sqlite3
from unittest.mock import Mock

import pytest
import requests

from config import Config

from database.cloud_connection import (
    CloudRow,
    CloudCursor,
    CloudConnection,
    encode_value,
    decode_value,
)

from database.connection import (
    get_connection,
    uses_cloud_database,
    transaction,
)

from database.health import check_database_ready


# ==========================================
# 01. Test Helpers
# ==========================================

def make_response(
    *,
    baton=None,
    columns=None,
    rows=None,
    rowcount=0,
    lastrowid=None,
):

    response = Mock()
    response.status_code = 200

    response.json.return_value = {
        "baton": baton,
        "results": [
            {
                "type": "ok",
                "response": {
                    "type": "execute",
                    "result": {
                        "cols": [
                            {"name": name}
                            for name in (columns or [])
                        ],
                        "rows": rows or [],
                        "affected_row_count": rowcount,
                        "last_insert_rowid": lastrowid,
                    },
                },
            }
        ],
    }

    return response


def make_error_response(code):

    response = Mock()
    response.status_code = 200

    response.json.return_value = {
        "baton": None,
        "results": [
            {
                "type": "error",
                "error": {
                    "code": code,
                    "message": "Synthetic test error",
                },
            }
        ],
    }

    return response


@pytest.fixture
def cloud(monkeypatch):

    monkeypatch.setattr(
        Config,
        "TURSO_DATABASE_URL",
        "libsql://test.example.invalid",
    )

    monkeypatch.setattr(
        Config,
        "TURSO_AUTH_TOKEN",
        "synthetic-test-token",
    )

    conn = CloudConnection()

    conn._session.post = Mock()

    yield conn

    conn._session.close()


# ==========================================
# 02. Data Type Conversion
# ==========================================

@pytest.mark.parametrize(
    "value",
    [
        None,
        100,
        -10,
        0,
        105.5,
        "TRUST OPS",
        "보안 데이터",
        "",
        b"test",
    ],
)
def test_value_roundtrip(value):

    assert decode_value(
        encode_value(value)
    ) == value


@pytest.mark.parametrize(
    "value",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
    ],
)
def test_nonfinite_value_rejected(value):

    with pytest.raises(sqlite3.DataError):
        encode_value(value)


def test_unsupported_parameter():

    with pytest.raises(sqlite3.InterfaceError):
        encode_value({"invalid": True})


def test_unsupported_response_type():

    with pytest.raises(sqlite3.DataError):
        decode_value({"type": "unknown"})


# ==========================================
# 03. Row / Cursor Compatibility
# ==========================================

def test_cloud_row_access():

    row = CloudRow(
        ["id", "value"],
        [1, 105],
    )

    assert row[0] == 1
    assert row["value"] == 105
    assert len(row) == 2

    assert dict(row) == {
        "id": 1,
        "value": 105,
    }


def test_cloud_cursor():

    cursor = CloudCursor({
        "cols": [
            {"name": "id"},
            {"name": "value"},
        ],
        "rows": [
            [
                {"type": "integer", "value": "1"},
                {"type": "integer", "value": "100"},
            ],
            [
                {"type": "integer", "value": "2"},
                {"type": "integer", "value": "105"},
            ],
        ],
        "affected_row_count": 2,
        "last_insert_rowid": "2",
    })

    assert cursor.lastrowid == 2
    assert cursor.rowcount == 2

    assert cursor.fetchone()["value"] == 100

    remaining = cursor.fetchall()

    assert len(remaining) == 1
    assert remaining[0]["value"] == 105

    assert cursor.fetchone() is None


def test_cursor_iteration():

    cursor = CloudCursor({
        "cols": [{"name": "value"}],
        "rows": [
            [{"type": "integer", "value": "100"}],
            [{"type": "integer", "value": "105"}],
        ],
    })

    assert [row[0] for row in cursor] == [
        100,
        105,
    ]


# ==========================================
# 04. SQL Execution
# ==========================================

def test_parameter_binding(cloud):

    cloud._session.post.return_value = make_response(
        rowcount=1,
        lastrowid="1",
    )

    cursor = cloud.execute(
        "INSERT INTO readings VALUES (?)",
        (105,),
    )

    payload = (
        cloud._session.post.call_args.kwargs["json"]
    )

    statement = payload["requests"][0]["stmt"]

    assert statement["sql"] == (
        "INSERT INTO readings VALUES (?)"
    )

    assert statement["args"] == [
        {"type": "integer", "value": "105"}
    ]

    assert cursor.lastrowid == 1
    assert cursor.rowcount == 1

    assert (
        cloud._session.post.call_args.kwargs[
            "allow_redirects"
        ]
        is False
    )


def test_select_result(cloud):

    cloud._session.post.return_value = make_response(
        columns=["value"],
        rows=[
            [{"type": "integer", "value": "105"}]
        ],
    )

    row = cloud.execute(
        "SELECT value FROM readings"
    ).fetchone()

    assert row["value"] == 105


def test_execute_script(cloud):

    cloud._session.post.return_value = make_response()

    cloud.executescript("""
        CREATE TABLE sample (
            id INTEGER PRIMARY KEY
        );

        INSERT INTO sample VALUES (1);
    """)

    assert cloud._session.post.call_count == 2


# ==========================================
# 05. Transaction Management
# ==========================================

def test_transaction_commit(cloud):

    cloud._session.post.side_effect = [
        make_response(baton="baton-1"),
        make_response(baton="baton-2"),
        make_response(baton=None),
    ]

    cloud.execute("BEGIN IMMEDIATE")

    assert cloud.in_transaction

    cloud.execute(
        "UPDATE readings SET value = ?",
        (120,),
    )

    cloud.commit()

    assert not cloud.in_transaction

    calls = cloud._session.post.call_args_list

    assert calls[1].kwargs["json"]["baton"] == (
        "baton-1"
    )

    assert calls[2].kwargs["json"]["baton"] == (
        "baton-2"
    )

    assert (
        calls[2].kwargs["json"]["requests"][0]
        ["stmt"]["sql"]
        == "COMMIT"
    )


def test_transaction_rollback(cloud):

    cloud._session.post.side_effect = [
        make_response(baton="baton-1"),
        make_response(baton=None),
    ]

    cloud.execute("BEGIN IMMEDIATE")

    cloud.rollback()

    assert not cloud.in_transaction

    payload = (
        cloud._session.post.call_args.kwargs["json"]
    )

    assert payload["baton"] == "baton-1"

    assert (
        payload["requests"][0]["stmt"]["sql"]
        == "ROLLBACK"
    )


def test_commit_without_transaction(cloud):

    cloud.commit()

    cloud._session.post.assert_not_called()


def test_rollback_without_transaction(cloud):

    cloud.rollback()

    cloud._session.post.assert_not_called()


def test_transaction_context_rollback(monkeypatch):

    conn = Mock()

    monkeypatch.setattr(
        "database.connection.get_connection",
        lambda db_path=None: conn,
    )

    with pytest.raises(RuntimeError):

        with transaction(immediate=True):

            raise RuntimeError("Synthetic failure")

    conn.execute.assert_called_once_with(
        "BEGIN IMMEDIATE"
    )

    conn.rollback.assert_called_once()
    conn.commit.assert_not_called()
    conn.close.assert_called_once()


# ==========================================
# 06. Error Handling / Security
# ==========================================

def test_missing_cloud_configuration(monkeypatch):

    monkeypatch.setattr(
        Config,
        "TURSO_AUTH_TOKEN",
        None,
    )

    with pytest.raises(sqlite3.OperationalError):
        CloudConnection()


def test_insecure_url_rejected(monkeypatch):

    monkeypatch.setattr(
        Config,
        "TURSO_DATABASE_URL",
        "http://test.example.invalid",
    )

    monkeypatch.setattr(
        Config,
        "TURSO_AUTH_TOKEN",
        "synthetic-test-token",
    )

    with pytest.raises(sqlite3.OperationalError):
        CloudConnection()


def test_constraint_error(cloud):

    cloud._session.post.return_value = (
        make_error_response("SQLITE_CONSTRAINT")
    )

    with pytest.raises(sqlite3.IntegrityError):

        cloud.execute("INSERT INTO sample VALUES (1)")


def test_sql_error(cloud):

    cloud._session.post.return_value = (
        make_error_response("SQLITE_ERROR")
    )

    with pytest.raises(sqlite3.OperationalError):

        cloud.execute("INVALID SQL")


def test_network_error(cloud):

    cloud._session.post.side_effect = (
        requests.ConnectionError(
            "Synthetic network failure"
        )
    )

    with pytest.raises(sqlite3.OperationalError):

        cloud.execute("SELECT 1")

    assert cloud._broken is True


def test_timeout_does_not_expose_secret(cloud):

    cloud._session.post.side_effect = (
        requests.Timeout("synthetic-test-token")
    )

    with pytest.raises(
        sqlite3.OperationalError
    ) as error:

        cloud.execute("SELECT 1")

    assert "synthetic-test-token" not in str(
        error.value
    )


def test_http_error(cloud):

    response = Mock()
    response.status_code = 401

    cloud._session.post.return_value = response

    with pytest.raises(sqlite3.OperationalError):

        cloud.execute("SELECT 1")


def test_closed_connection(cloud):

    cloud.close()

    with pytest.raises(sqlite3.OperationalError):

        cloud.execute("SELECT 1")


def test_close_is_idempotent(cloud):

    cloud.close()
    cloud.close()

    assert cloud._closed is True


# ==========================================
# 07. Backend Selection / Isolation
# ==========================================

def test_sqlite_backend(monkeypatch):

    monkeypatch.setattr(
        Config,
        "DB_BACKEND",
        "sqlite",
    )

    assert not uses_cloud_database()


def test_turso_live_backend(monkeypatch):

    monkeypatch.setattr(
        Config,
        "DB_BACKEND",
        "turso",
    )

    assert uses_cloud_database()

    assert uses_cloud_database(
        Config.LIVE_DB_PATH
    )


def test_turso_lab_remains_local(
    monkeypatch,
    tmp_path,
):

    monkeypatch.setattr(
        Config,
        "DB_BACKEND",
        "turso",
    )

    lab_path = tmp_path / "lab.db"

    assert not uses_cloud_database(lab_path)

    conn = get_connection(lab_path)

    try:

        assert isinstance(
            conn,
            sqlite3.Connection,
        )

    finally:

        conn.close()


def test_invalid_backend(monkeypatch):

    monkeypatch.setattr(
        Config,
        "DB_BACKEND",
        "invalid",
    )

    with pytest.raises(sqlite3.OperationalError):

        uses_cloud_database()


# ==========================================
# 08. Cloud Health Check
# ==========================================

def test_cloud_health_ready(monkeypatch):

    monkeypatch.setattr(
        Config,
        "DB_BACKEND",
        "turso",
    )

    conn = Mock()

    conn.execute.side_effect = [
        Mock(),
        [
            ("readings",),
            ("system_status",),
            ("incidents",),
            ("request_logs",),
            ("response_actions",),
        ],
    ]

    monkeypatch.setattr(
        "database.health.get_connection",
        lambda: conn,
    )

    assert check_database_ready() is True

    conn.close.assert_called_once()


def test_cloud_health_missing_tables(monkeypatch):

    monkeypatch.setattr(
        Config,
        "DB_BACKEND",
        "turso",
    )

    conn = Mock()

    conn.execute.side_effect = [
        Mock(),
        [("readings",)],
    ]

    monkeypatch.setattr(
        "database.health.get_connection",
        lambda: conn,
    )

    assert check_database_ready() is False


def test_cloud_health_connection_failure(
    monkeypatch,
):

    monkeypatch.setattr(
        Config,
        "DB_BACKEND",
        "turso",
    )

    def failed_connection():

        raise sqlite3.OperationalError(
            "Synthetic connection failure"
        )

    monkeypatch.setattr(
        "database.health.get_connection",
        failed_connection,
    )

    assert check_database_ready() is False