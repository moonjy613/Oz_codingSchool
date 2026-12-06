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


## Day05 종료 후 DB 재검증

사용자 제공 MySQL 재검증 기록의 기준은 `c0626741b095932157ea7a89cca571cc1fd2080f`, 실행 시각은 2026-12-06 오후(KST)다.

| 항목 | 검증 결과 |
| --- | --- |
| Alembic `current` / `heads` | 모두 `2e8404b01b74` |
| Alembic `check` | `No new upgrade operations detected.` |
| MySQL 업무 테이블 | `users`, `patients`, `medical_records`, `xray_images`, `ai_analysis_results` |
| 리비전 관리 테이블 | `alembic_version` |

업무 테이블 5개는 ORM과 초기 리비전에도 정의되어 있다. `check` 결과는 Alembic의 자동 비교 범위에서 추가 작업이 감지되지 않았음을 뜻한다.

## 공식 ERD 대비 FK 타입

사용자가 공식 ERD 이미지와 실제 DB를 직접 대조한 결과, 유일한 타입 차이는 `xray_images.uploader_id`다. 공식 ERD에서는 `BIGINT`이고 실제 DB, ORM, 초기 리비전에서는 `INT`다. 참조 대상인 `users.id`는 `INT`다. MySQL의 정수 FK는 참조하는 열과 참조되는 열의 정수 폭과 부호(signed/unsigned)가 일치해야 한다. 설계 예외의 팀·멘토 승인 여부는 미확정이다.

## 외래 키 삭제 동작

| 외래 키 | 재검증에서 확인한 MySQL `ON DELETE` |
| --- | --- |
| `medical_records.patient_id` → `patients.id` | `NO ACTION` |
| `xray_images.record_id` → `medical_records.id` | `NO ACTION` |
| `xray_images.uploader_id` → `users.id` | `NO ACTION` |
| `ai_analysis_results.record_id` → `medical_records.id` | `CASCADE` |

초기 리비전은 AI 분석 결과 FK에만 `CASCADE`를 명시한다. InnoDB에서 `NO ACTION`은 `RESTRICT`와 같이 자식 행이 참조 중인 부모 행의 물리 삭제를 막는다. 표는 현재 구현의 삭제 동작을 기록한다.

## DB 제약조건과 회원가입 검증

`email`, `hashed_password`, `name`, `phone_number`는 ORM, 초기 리비전, 실제 DB에서 NULL을 허용한다. 사용자 대조 결과 공식 ERD에도 이 네 컬럼에 `NN` 표시가 없어 현재 정의와 일치한다. 회원가입 요청은 이메일, 비밀번호, 이름, 전화번호, 성별, 부서를 필수로 검증한다. 서비스는 요청의 `password`를 해싱해 `hashed_password`에 저장한다.

## 타임스탬프

`patients.created_at`은 ORM의 `datetime.now` 기본값을 사용한다. 나머지 네 테이블의 `created_at`은 DB 서버 기본값을 사용한다. `updated_at`이 있는 네 모델의 `onupdate`는 SQLAlchemy가 처리한다. 직접 SQL로 환자를 추가할 때는 `created_at`을 제공하고, 직접 SQL로 갱신할 때 수정 시각을 기록하려면 `updated_at`도 명시한다.
