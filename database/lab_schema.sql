-- 06. 시뮬레이션 테스트 결과 테이블
-- LAB 데이터베이스 전용

CREATE TABLE IF NOT EXISTS test_results (

    test_id INTEGER PRIMARY KEY,

    fixture_name TEXT NOT NULL,

    expected_result TEXT NOT NULL,

    actual_result TEXT NOT NULL,

    passed INTEGER NOT NULL,

    executed_at TEXT NOT NULL,

    CHECK (passed IN (0, 1)),

    CHECK (json_valid(expected_result) = 1),

    CHECK (json_valid(actual_result) = 1)

);

-- 시나리오별 테스트 이력 조회용 인덱스

CREATE INDEX IF NOT EXISTS idx_test_results_fixture
ON test_results (fixture_name, executed_at);