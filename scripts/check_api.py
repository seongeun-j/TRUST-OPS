import requests

from time import perf_counter
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from config import Config


# 01. API 요청 시작
started_at = perf_counter()

response = requests.get(
    Config.CISA_KEV_URL,
    timeout=10,
    allow_redirects=False
)

# 02. 응답시간 측정
response_ms = round(
    (perf_counter() - started_at) * 1000,
    2
)

# 03. 수집 시간 기록
fetched_at = datetime.now(timezone.utc)

fetched_at_kst = fetched_at.astimezone(
    ZoneInfo(Config.RECORD_TIMEZONE)
)

# 04. API 연결 정보 출력
print("=" * 50)
print("TRUST OPS - API Connection Test")
print("=" * 50)

print("HTTP STATUS:", response.status_code)
print("RESPONSE TIME:", response_ms, "ms")
print("CONTENT TYPE:", response.headers.get("Content-Type"))

# 05. HTTP 응답 검증
if response.status_code != 200:
    raise RuntimeError(
        f"Unexpected HTTP status: {response.status_code}"
    )

# 06. JSON 데이터 확인
data = response.json()

print("-" * 50)
print("TITLE:", data["title"])
print("CATALOG VERSION:", data["catalogVersion"])
print("SOURCE TIME:", data["dateReleased"])
print("TOTAL COUNT:", data["count"])
print("ACTUAL LIST COUNT:", len(data["vulnerabilities"]))

# 07. 수집 시간 확인
print("-" * 50)
print("FETCHED AT (UTC):", fetched_at.isoformat())
print("FETCHED AT (KST):", fetched_at_kst.isoformat())
print("RECORD DATE:", fetched_at_kst.date())
print("TIMEZONE:", Config.RECORD_TIMEZONE)

print("=" * 50)