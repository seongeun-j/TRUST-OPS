# TRUST OPS

Security Data Reliability & Infrastructure Monitoring System

공개 보안 위협 데이터의 신뢰성을 검증하고, 데이터 수집 과정에서 발생하는 장애를 감지하여 마지막 정상 데이터를 보호하고 복구하는 보안·인프라 운영 관제 시스템입니다.

## 서비스 접속

- https://trust-ops.onrender.com
- 로그인 및 회원가입 없이 이용 가능
- 무료 서버 특성상 최초 접속이 지연될 수 있습니다.

## 주요 기능

- CISA KEV 공개 보안 데이터 수집 및 정규화
- JSON Schema 기반 데이터 유효성 검증
- KST 기준 날짜별 데이터 저장 및 중복 방지
- 이전 저장값 대비 변화량 계산
- 장애 감지 및 대응 정책 적용
- 마지막 정상 데이터 보존 및 재시도 복구
- 운영 상태, 요청 성공률 및 응답 시간 모니터링
- LIVE 환경과 분리된 장애 시뮬레이션

## 기술 스택

| 구분 | 기술 |
|---|---|
| Backend | Python 3.14.8, Flask 3.1.3 |
| Frontend | HTML, CSS, JavaScript |
| Local Database | SQLite |
| Cloud Database | Turso |
| Data Source | CISA KEV |
| Validation | JSON Schema |
| Testing | Pytest |
| Web Server | Gunicorn |
| Deployment | Render |
| Version Control | Git, GitHub |

## 시스템 구조

    CISA KEV Public API
            |
        Collector
            |
        Normalizer
            |
        Validator
            |
        Storage / Incident Response
            |
        SQLite / Turso
            |
        Operations Dashboard

    Official Synthetic Fixtures
            |
        Simulation LAB
            |
        Isolated SQLite Database

## 주요 화면

| 화면 | 기능 |
|---|---|
| Overview | 보안 데이터 및 운영 상태 종합 관제 |
| Incidents | 장애 감지 및 대응 이력 |
| History | 날짜별 저장 기록 및 정규화 데이터 |
| Simulation LAB | 합성 장애 발생, 데이터 보존 및 복구 검증 |

## 로컬 실행 방법

Python 3.14.8 기준으로 작성되었습니다.

    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install -r requirements.txt
    python scripts/download_assets.py
    python scripts/verify_assets.py
    Copy-Item .env.example .env

.env 파일에 SECRET_KEY를 설정하고 로컬 SQLite 데이터베이스를 초기화한 후 실행합니다.

    python -c "from database.initialize import initialize_live_database; initialize_live_database()"
    python app.py

## 공식 평가 자산

ALEPH에서 제공하는 공개 합성 테스트 자산을 사용합니다.

공식 자산은 GitHub 저장소에 직접 포함하지 않으며,
scripts/download_assets.py를 통해 원본 제공처에서 다운로드합니다.

scripts/verify_assets.py를 통해 파일 무결성을 검증합니다.

## 장애 시뮬레이션 검증

Simulation LAB에서 다음 순서로 실행합니다.

    Reset LAB
        -> Normal D1-A
        -> Normal D1-B
        -> Timeout
        -> Retry

기대 결과:

| 단계 | 저장값 | 기록 수 | 상태 |
|---|---:|---:|---|
| Normal D1-A | 100 | 1 | fresh |
| Normal D1-B | 105 | 1 | fresh |
| Timeout | 105 | 1 | stale |
| Retry | 120 | 2 | fresh |

Timeout, Auth 401, Rate 429, Offline, Schema Break의
5가지 합성 장애 시나리오를 지원합니다.

## 테스트 및 검증 결과

- 전체 자동화 테스트: 319개 통과
- 외부 웹페이지 4개 정상 접속
- Application 및 Database Health Check 통과
- 합성 장애 시나리오 5개 통과
- 장애 발생 시 마지막 정상 데이터 보존 확인
- 재시도 및 다음 날짜 신규 기록 생성 확인
- LIVE API 5개 변경 없음 확인
- Git 이력 내 지정된 민감정보 패턴 검사 완료

## 보안 설계

- 환경변수를 통한 인증정보 관리
- 실제 환경변수, 데이터베이스 및 로그 Git 추적 제외
- SQL 파라미터 바인딩
- LIVE 및 LAB 데이터베이스 분리
- 세션 기반 LAB 접근 분리
- 외부 API 요청 타임아웃 및 오류 처리
- HTTPS 기반 서비스 제공

## 제한사항 및 개선 방향

- Render 무료 서버는 미사용 시 절전 상태로 전환됩니다.
- LAB 데이터는 서버 재시작 시 초기화될 수 있습니다.
- LIVE 데이터는 Turso 클라우드 데이터베이스에 저장합니다.
- 클라우드 DB 비정상 응답 및 연결 종료 예외 처리는 추가 개선 대상입니다.
- 공식 평가 자산 다운로드는 원본 제공처의 가용성에 의존합니다.

## 개발 정보

- Developer: 정성은
- Program: SKT ALEPH
- Assignment: T04
- Project: TRUST OPS
- Development Period: December 2026

