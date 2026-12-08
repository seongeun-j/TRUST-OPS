import pytest

from config import Config

from services.normalizer import (
    normalize_cisa_kev,
    get_record_date,
    NormalizationError
)


# 테스트용 정상 수집 결과
@pytest.fixture
def collection_result():

    return {
        "signal_id": Config.SIGNAL_ID,
        "source_url": Config.CISA_KEV_URL,
        "success": True,
        "completed_at": "2026-12-08T06:00:00+00:00",
        "raw_data": {
            "count": 2,
            "dateReleased": "2026-12-07T17:52:49Z",
            "vulnerabilities": [{}, {}]
        }
    }


# 1. 정상 데이터 정규화
def test_normalize_success(collection_result):

    reading = normalize_cisa_kev(collection_result)

    assert reading == {
        "signal_id": Config.SIGNAL_ID,
        "normalized_value": 2,
        "unit": Config.SOURCE_UNIT,
        "source_name": Config.SOURCE_NAME,
        "source_url": Config.CISA_KEV_URL,
        "source_time": "2026-12-07T17:52:49Z",
        "fetched_at": "2026-12-08T06:00:00+00:00",
        "record_timezone": "Asia/Seoul",
        "record_date": "2026-12-08"
    }


# 2. 수집 실패 데이터 차단
def test_normalize_failed_collection(collection_result):

    collection_result["success"] = False

    with pytest.raises(
        NormalizationError,
        match="Cannot normalize failed collection"
    ):

        normalize_cisa_kev(collection_result)


# 3. 비정상 원본 데이터 차단
def test_normalize_invalid_raw_data(collection_result):

    collection_result["raw_data"] = []

    with pytest.raises(
        NormalizationError,
        match="Raw data must be a dictionary"
    ):

        normalize_cisa_kev(collection_result)


# 4. 필수 필드 누락 감지
def test_normalize_missing_count(collection_result):

    del collection_result["raw_data"]["count"]

    with pytest.raises(
        NormalizationError,
        match="Missing required field: count"
    ):

        normalize_cisa_kev(collection_result)


# 5. 원본 자료형 유지
def test_normalize_preserves_original_type(collection_result):

    collection_result["raw_data"]["count"] = "2"

    reading = normalize_cisa_kev(collection_result)

    assert reading["normalized_value"] == "2"
    assert isinstance(reading["normalized_value"], str)


# 6. 출처 시간 누락 허용
def test_normalize_missing_source_time(collection_result):

    del collection_result["raw_data"]["dateReleased"]

    reading = normalize_cisa_kev(collection_result)

    assert reading["source_time"] is None


# 7. KST 날짜 경계 검증
@pytest.mark.parametrize(
    "fetched_at, expected_date",
    [
        (
            "2026-12-08T06:09:07+00:00",
            "2026-12-08"
        ),
        (
            "2026-12-08T14:59:59+00:00",
            "2026-12-08"
        ),
        (
            "2026-12-08T15:00:00+00:00",
            "2026-12-09"
        ),
        (
            "2026-12-31T15:00:00+00:00",
            "2027-01-01"
        ),
        (
            "2026-12-08T15:00:00Z",
            "2026-12-09"
        )
    ]
)
def test_record_date_conversion(
    fetched_at,
    expected_date
):

    assert get_record_date(fetched_at) == expected_date


# 8. 비정상 수집 시간 차단
@pytest.mark.parametrize(
    "fetched_at",
    [
        None,
        12345,
        "",
        "invalid-date",
        "2026-12-08T15:00:00",
        "2026-02-30T15:00:00+00:00"
    ]
)
def test_invalid_fetched_time(fetched_at):

    with pytest.raises(NormalizationError):

        get_record_date(fetched_at)