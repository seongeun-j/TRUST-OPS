from services.collector import fetch_cisa_kev

from services.normalizer import (
    normalize_cisa_kev,
    NormalizationError
)

from services.validator import (
    validate_cisa_raw,
    validate_normalized_reading,
    validate_reading_status,
    DataValidationError
)


# LIVE 데이터 수집 및 검증 파이프라인
def process_live_reading():

    # 1. 외부 API 데이터 수집
    collection_result = fetch_cisa_kev()

    # 2. 처리 결과 기본 구조 생성
    result = {
        "signal_id": collection_result["signal_id"],
        "success": False,
        "stage": "collector",
        "reading": None,
        "status": None,
        "error_code": collection_result["error_code"],
        "error_detail": collection_result["error_detail"],
        "collection": {
            key: value
            for key, value in collection_result.items()
            if key != "raw_data"
        }
    }

    # 3. 수집 실패 처리
    if not collection_result["success"]:

        result["status"] = {
            "freshness": "stale",
            "error_code": result["error_code"]
        }

        validate_reading_status(result["status"])

        return result

    try:

        # 4. 원본 데이터 검증
        result["stage"] = "raw_validation"

        validate_cisa_raw(
            collection_result["raw_data"]
        )

        # 5. 데이터 정규화
        result["stage"] = "normalization"

        reading = normalize_cisa_kev(
            collection_result
        )

        # 6. 공식 Schema 검증
        result["stage"] = "schema_validation"

        validate_normalized_reading(reading)

    except (NormalizationError, DataValidationError) as error:

        result["error_code"] = "schema_error"
        result["error_detail"] = str(error)

        result["status"] = {
            "freshness": "stale",
            "error_code": "schema_error"
        }

        validate_reading_status(result["status"])

        return result

    # 7. 모든 검증을 통과한 데이터 처리
    result["success"] = True
    result["stage"] = "completed"
    result["reading"] = reading
    result["error_code"] = "none"
    result["error_detail"] = None

    result["status"] = {
        "freshness": "fresh",
        "error_code": "none"
    }

    validate_reading_status(result["status"])

    return result