import json
import math

from jsonschema import Draft202012Validator, FormatChecker
from config import Config
from services.normalizer import get_record_date, NormalizationError

# 데이터 검증 오류 정의
class DataValidationError(ValueError):
    pass


# CISA KEV 원본 데이터 검증
def validate_cisa_raw(raw_data):

    # 최상위 데이터 구조 확인
    if not isinstance(raw_data, dict):

        raise DataValidationError(
            "Raw data must be a dictionary"
        )

    # 필수 필드 확인
    required_fields = [
        "count",
        "vulnerabilities"
    ]

    for field in required_fields:

        if field not in raw_data:

            raise DataValidationError(
                f"Missing required field: {field}"
            )

    # 취약점 개수 자료형 검증
    count = raw_data["count"]

    if type(count) is not int:

        raise DataValidationError(
            "Count must be an integer"
        )

    # 취약점 개수 범위 검증
    if count < 0:

        raise DataValidationError(
            "Count must not be negative"
        )

    # 취약점 목록 자료형 검증
    vulnerabilities = raw_data["vulnerabilities"]

    if not isinstance(vulnerabilities, list):

        raise DataValidationError(
            "Vulnerabilities must be a list"
        )
    # 원본 데이터 개수 일치 여부 검증
    actual_count = len(vulnerabilities)

    if count != actual_count:

        raise DataValidationError(
            f"Count mismatch: declared={count}, actual={actual_count}"
        )
        
    return True

    # 공식 JSON Schema 불러오기
def load_schema(filename):

    schema_path = Config.OFFICIAL_DIR / filename

    with schema_path.open(
        "r",
        encoding="utf-8"
    ) as file:

        return json.load(file)


# 공식 JSON Schema 검증기 생성
READING_VALIDATOR = Draft202012Validator(
    load_schema("normalized-reading.schema.json"),
    format_checker=FormatChecker()
)

STATUS_VALIDATOR = Draft202012Validator(
    load_schema("reading-status.schema.json"),
    format_checker=FormatChecker()
)

# 정규화 데이터 공식 규격 검증
def validate_normalized_reading(reading):

    error = next(
        READING_VALIDATOR.iter_errors(reading),
        None
    )

    if error is not None:

        raise DataValidationError(
            f"Normalized schema error: {error.message}"
        )

    # 무한대 및 NaN 방지
    value = reading["normalized_value"]

    try:
        finite = math.isfinite(value)

    except OverflowError:
        finite = False

    if not finite:

        raise DataValidationError(
            "Normalized value must be finite"
        )

    # KST 기준 기록 날짜 일치 여부 검증
    try:

        expected_date = get_record_date(
            reading["fetched_at"]
        )

    except NormalizationError as error:

        raise DataValidationError(str(error)) from error

    if reading["record_date"] != expected_date:

        raise DataValidationError(
            "Record date does not match KST fetched date"
        )

    return True

# 데이터 상태 공식 규격 검증
def validate_reading_status(status):

    error = next(
        STATUS_VALIDATOR.iter_errors(status),
        None
    )

    if error is not None:

        raise DataValidationError(
            f"Status schema error: {error.message}"
        )

    return True