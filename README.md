# TRUST OPS

Security Data Reliability & Infrastructure Monitoring System

## 프로젝트 소개

공개 보안 위협 데이터의 신뢰성을 검증하고,
데이터 수집 과정에서 발생하는 장애를 감지하여
기존 데이터를 보호하고 정상 상태로 복구하는
보안·인프라 운영 관제 시스템입니다.

## 프로젝트 목표

- 공개 보안 데이터 수집 및 정규화
- 데이터 유효성 및 무결성 검증
- 장애 감지 및 대응 정책 구현
- 마지막 정상 데이터 보호
- 장애 복구 및 운영 이력 관리
- 인프라 상태 및 운영 지표 모니터링
- 독립적인 장애 시뮬레이션 환경 구축

## 기술 스택

- Backend: Python, Flask
- Frontend: HTML, CSS, JavaScript
- Database: SQLite
- Data Source: CISA KEV
- Testing: Pytest, JSON Schema
- Version Control: Git, GitHub

## 개발 환경

- OS: Windows
- IDE: Visual Studio Code
- Terminal: PowerShell
- Python: 3.14.8
- SQLite: 3.50.4
- Flask: 3.1.3

## 개발 원칙

- 실제 데이터와 시뮬레이션 데이터 분리
- 장애 발생 시 마지막 정상 데이터 유지
- 민감정보 및 비밀정보 노출 방지
- 기능별 테스트 및 개발 이력 관리
- 단일 프로젝트 기반의 순차적 기능 구현

## 개발 현황

- [x] 프로젝트 주제 선정
- [x] 공식 평가 기준 분석
- [x] 공개 API 비교 및 호출 검증
- [x] 시스템 아키텍처 설계
- [x] 데이터베이스 설계
- [x] UI/UX 설계 방향 수립
- [x] 개발 환경 구성
- [x] 공식 파일 무결성 검증
- [x] 기본 Flask 서버 및 Liveness Check
- [ ] 데이터베이스 구현
- [ ] 데이터 수집 및 정규화
- [ ] 장애 감지 및 대응
- [ ] 운영 모니터링
- [ ] 통합 대시보드
- [ ] Simulation LAB
- [ ] 공식 평가 기준 검증
- [ ] 실제 데이터 관찰 및 기록
- [ ] 공개 배포 및 제출