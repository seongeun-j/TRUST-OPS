import math
import sqlite3
import base64

import requests

from config import Config


class CloudRow:

    def __init__(self, columns, values):
        self._columns = columns
        self._values = values

    def keys(self):
        return list(self._columns)

    def __getitem__(self, key):
        if isinstance(key, (int, slice)):
            return self._values[key]

        return self._values[self._columns.index(key)]

    def __iter__(self):
        return iter(self._values)

    def __len__(self):
        return len(self._values)


class CloudCursor:

    def __init__(self, result):

        columns = [
            column["name"]
            for column in result.get("cols", [])
        ]

        self._rows = [
            CloudRow(
                columns,
                [decode_value(value) for value in row]
            )
            for row in result.get("rows", [])
        ]

        self._position = 0

        self.rowcount = result.get("affected_row_count", 0)

        rowid = result.get("last_insert_rowid")
        self.lastrowid = int(rowid) if rowid is not None else None

    def fetchone(self):

        if self._position >= len(self._rows):
            return None

        row = self._rows[self._position]
        self._position += 1

        return row

    def fetchall(self):

        rows = self._rows[self._position:]
        self._position = len(self._rows)

        return rows

    def __iter__(self):

        while True:
            row = self.fetchone()

            if row is None:
                break

            yield row


def encode_value(value):

    if value is None:
        return {"type": "null"}

    if isinstance(value, int):
        return {
            "type": "integer",
            "value": str(int(value))
        }

    if isinstance(value, float):

        if not math.isfinite(value):
            raise sqlite3.DataError("Non-finite numeric value")

        return {
            "type": "float",
            "value": value
        }

    if isinstance(value, str):
        return {
            "type": "text",
            "value": value
        }

    if isinstance(value, bytes):
        return {
            "type": "blob",
            "base64": base64.b64encode(value).decode("ascii")
        }

    raise sqlite3.InterfaceError("Unsupported parameter type")


def decode_value(value):

    value_type = value["type"]

    if value_type == "null":
        return None

    if value_type == "integer":
        return int(value["value"])

    if value_type == "float":
        return float(value["value"])

    if value_type == "text":
        return value["value"]

    if value_type == "blob":
        return base64.b64decode(value["base64"])

    raise sqlite3.DataError("Unsupported response value type")


class CloudConnection:

    def __init__(self):

        url = Config.TURSO_DATABASE_URL
        token = Config.TURSO_AUTH_TOKEN

        if not url or not token:
            raise sqlite3.OperationalError(
                "Cloud database configuration is missing"
            )

        if url.startswith("libsql://"):
            url = url.replace("libsql://", "https://", 1)

        if not url.startswith("https://"):
            raise sqlite3.OperationalError(
                "Cloud database requires HTTPS"
            )

        self._endpoint = url.rstrip("/") + "/v2/pipeline"

        self._session = requests.Session()

        self._session.headers.update({
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        })

        self._baton = None
        self._closed = False
        self._broken = False

    @property
    def in_transaction(self):
        return self._baton is not None

    def _request(self, requests_list):

        if self._closed or self._broken:
            raise sqlite3.OperationalError(
                "Cloud database connection is unavailable"
            )

        payload = {"requests": requests_list}

        if self._baton is not None:
            payload["baton"] = self._baton

        try:

            response = self._session.post(
                self._endpoint,
                json=payload,
                timeout=(
                    Config.TURSO_CONNECT_TIMEOUT,
                    Config.TURSO_READ_TIMEOUT
                ),
                allow_redirects=False
            )

            if response.status_code != 200:
                raise ValueError("Unexpected HTTP status")

            data = response.json()

            self._baton = data.get("baton")

            return data["results"]

        except (
            requests.RequestException,
            ValueError,
            KeyError,
            TypeError
        ):

            self._broken = True

            raise sqlite3.OperationalError(
                "Cloud database request failed"
            ) from None

    def execute(self, sql, parameters=()):

        stmt = {
            "sql": sql,
            "args": [
                encode_value(value)
                for value in parameters
            ]
        }

        results = self._request([
            {
                "type": "execute",
                "stmt": stmt
            }
        ])

        result = results[0]

        if result["type"] == "error":

            code = result.get("error", {}).get("code", "")

            if "CONSTRAINT" in code:
                raise sqlite3.IntegrityError(
                    "Cloud database constraint violation"
                )

            raise sqlite3.OperationalError(
                "Cloud SQL execution failed"
            )

        return CloudCursor(
            result["response"]["result"]
        )

    def executescript(self, script):

        statement = ""

        for character in script:

            statement += character

            if (
                character == ";"
                and sqlite3.complete_statement(statement)
            ):

                self.execute(statement)
                statement = ""

        if statement.strip():
            self.execute(statement)

    def commit(self):

        if self.in_transaction:
            self.execute("COMMIT")

    def rollback(self):

        if self.in_transaction and not self._broken:
            self.execute("ROLLBACK")

    def close(self):

        if self._closed:
            return

        try:

            if self._baton is not None and not self._broken:

                self._request([
                    {"type": "close"}
                ])

        finally:

            self._session.close()
            self._closed = True