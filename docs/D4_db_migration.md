# 4일차 DB 마이그레이션

## 데이터베이스 환경 및 ORM

Docker Compose로 MySQL 8.0을 실행하고 `ai_health` 데이터베이스를 구성했다. SQLAlchemy ORM으로 정의한 업무 모델 5개를 Alembic 마이그레이션에 반영했다.

| 업무 테이블 | 용도 |
| --- | --- |
| `users` | 사용자 정보 |
| `patients` | 환자 정보 |
| `medical_records` | 진료 기록 |
| `xray_images` | X-ray 이미지 정보 |
| `ai_analysis_results` | AI 분석 결과 |

## Alembic 마이그레이션 및 검증

| 명령 | 결과 |
| --- | --- |
| `alembic upgrade head` | 최신 revision `2e8404b01b74`를 MySQL에 적용했다. |
| `alembic current` | 적용된 revision이 `2e8404b01b74 (head)`임을 확인했다. |
| `alembic check` | 추가 마이그레이션 작업이 감지되지 않았다. |

## DBeaver ERD 확인

DBeaver에서 실제 MySQL의 `ai_health` 스키마를 열어 업무 테이블 5개와 Alembic 버전 관리용 `alembic_version` 테이블 1개를 확인했다. ERD에는 진료 기록과 환자, X-ray 이미지와 진료 기록 및 업로더, AI 분석 결과와 진료 기록 사이의 외래 키 관계가 표시된다.

![DBeaver에서 확인한 ai_health 데이터베이스 ERD](./day04_erd.png)

## 병합 및 확인 상태

| 항목 | 상태 |
| --- | --- |
| `day04` 브랜치 병합 | 확인 |
| 설계 원본 ERD와 적용된 DB의 전체 컬럼 및 제약조건 대조 | 미확인 |
| `main`/`develop` 최종 병합 | 미확인 |
