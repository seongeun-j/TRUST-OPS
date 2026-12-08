from datetime import datetime
from zoneinfo import ZoneInfo
from config import Config


# 정규화 오류 정의
class NormalizationError(ValueError):
    pass

# 수집 시간을 KST 기준 기록 날짜로 변환
def get_record_date(fetched_at):

    if not isinstance(fetched_at, str):

        raise NormalizationError(
            "Fetched time must be a string"
        )

    try:

        fetched_datetime = datetime.fromisoformat(
            fetched_at
        )

    except ValueError:

        raise NormalizationError(
            "Invalid fetched time format"
        )

    # 시간대 정보 누락 방지
    if fetched_datetime.utcoffset() is None:

        raise NormalizationError(
            "Fetched time must include timezone"
        )

    # 한국 시간으로 변환
    kst_datetime = fetched_datetime.astimezone(
        ZoneInfo(Config.RECORD_TIMEZONE)
    )

    return kst_datetime.date().isoformat()

# CISA KEV 데이터 정규화
def normalize_cisa_kev(collection_result):

    # Collector 수집 성공 여부 확인
    if collection_result.get("success") is not True:

        raise NormalizationError(
            "Cannot normalize failed collection"
        )

    # 원본 데이터 가져오기
    raw_data = collection_result.get("raw_data")

    if not isinstance(raw_data, dict):

        raise NormalizationError(
            "Raw data must be a dictionary"
        )

    # 필수 원본 필드 확인
    if "count" not in raw_data:

        raise NormalizationError(
            "Missing required field: count"
        )

    # 공식 규격에 맞는 데이터 구조 생성
    normalized_data = {
        "signal_id": collection_result["signal_id"],
        "normalized_value": raw_data["count"],
        "unit": Config.SOURCE_UNIT,
        "source_name": Config.SOURCE_NAME,
        "source_url": collection_result["source_url"],
        "source_time": raw_data.get("dateReleased"),
        "fetched_at": collection_result["completed_at"],
        "record_timezone": Config.RECORD_TIMEZONE,
        "record_date": get_record_date(
            collection_result["completed_at"]
        )       
    }

    return normalized_data