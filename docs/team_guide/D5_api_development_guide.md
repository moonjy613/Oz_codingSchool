# Day05 API 개발 가이드

**Team 1 · FastAPI, SQLAlchemy 2.0 비동기 세션, MySQL 8.0**

Day04에서 준비한 User ORM과 MySQL을 사용해 회원 CRUD API를 구현한다. 개인 작업은 `day05`에 먼저 통합하고, 통합 검증을 마친 뒤 `main`에 병합한다. 저장소에 공유할 때의 문서 경로는 `docs/D5_api_development_guide.md`다.

## 1. 기존 실습 API와 신규 API

| 항목 | 기존 실습 API | Day05 회원 API |
| --- | --- | --- |
| 라우터 | `app/apis/practice_apis.py` | `app/apis/users.py` |
| 경로 | `/practice_api` | `/api/v1/users` |
| 저장소 | 메모리의 `user_list` | MySQL |
| 실행 방식 | 기존 동기 함수 `def` | 비동기 함수 `async def` |
| ID | `next_user_id` | DB 자동 증가 |

`practice_apis.py`의 코드, 요청·응답 형식, 경로, 동작을 그대로 보존한다. `app/main.py`에서 기존 라우터 등록을 유지하고, 신규 회원 라우터는 프런트엔드의 GET `catch_all()` 선언 전에 등록한다. 신규 라우터에는 `prefix="/api/v1/users"`, `tags=["Users"]`를 지정한다. 목록 및 생성 핸들러의 하위 경로는 `""`, 상세·수정·삭제 핸들러는 `"/{user_id}"`를 사용한다.

## 2. HTTP 계약

| 메서드 | 경로 | 성공 | 응답 |
| --- | --- | --- | --- |
| GET | `/api/v1/users` | 200 | `list[UserResponse]`, 결과가 없으면 `[]` |
| GET | `/api/v1/users/{user_id}` | 200 | `UserResponse` |
| POST | `/api/v1/users` | 201 | `UserResponse` |
| PATCH | `/api/v1/users/{user_id}` | 200 | `UserResponse` |
| DELETE | `/api/v1/users/{user_id}` | 204 | 본문 없음 |

**오류 계약 초안.** 요청 형식·필수값·허용값 검증 실패는 422, 대상 회원이 없는 경우는 404, 이메일 중복은 409로 처리한다. 비활성 회원을 404로 취급할지는 삭제 정책과 함께 확정한다. 예상 가능한 업무 오류는 Service에서 구분하고 Router에서 HTTP 상태로 매핑한다.

## 3. 레이어별 책임

| 레이어 | 파일 | 책임 |
| --- | --- | --- |
| Router | `app/apis/users.py` | 경로와 상태 코드 선언, 요청·응답 스키마 적용, 세션 주입, Service 호출, 업무 오류 매핑 |
| Schema | `app/schemas/users.py` | Pydantic 요청 검증 및 공개 응답 필드 정의 |
| Service | `app/services/users.py` | 중복 확인, 비밀번호 해시, 서버 지정 필드 적용, 삭제 정책, 쓰기 트랜잭션 관리 |
| Repository | `app/repositories/users.py` | `select().where()`, `await db.execute()`, `db.add()`, ORM 속성 변경, 삭제 정책에 따른 DB 작업 |
| Model | `app/models/users.py` | Day04 ORM의 컬럼, 타입, 제약조건, 기본값 재사용 |
| Database | `app/core/db/databases.py` | 기존 엔진 및 요청 단위 `AsyncSession` 관리 |

호출 흐름은 Router → Service → Repository → MySQL이다. Router에서 Schema를 사용하고 Repository에서 ORM 모델을 참조한다.

Router는 `db: AsyncSession = Depends(async_get_db)`로 세션을 주입받고 같은 세션을 하위 계층으로 전달한다. 엔진과 세션 종료는 기존 DB 모듈이 담당한다. Repository는 조회 결과를 반환하고 쓰기 작업을 세션에 반영한다. 필요 시 `await db.flush()`로 제약조건과 DB 생성 값을 확인한다. Service는 쓰기 작업마다 `await db.commit()`으로 확정하고, 확정 전 실패 시 `await db.rollback()`을 호출한다. DB 생성값이 응답에 필요하면 객체 상태와 세션 설정에 맞춰 `await db.refresh(user)`를 사용한다. DB에 이메일 고유 제약이 있으면 동시 요청으로 발생한 해당 제약 위반도 롤백 후 409로 매핑한다. 다른 무결성 오류는 원인에 따라 별도로 처리한다.

### 계층 간 함수 계약 초안

아래 함수는 모두 `async def`로 작성한다. `db`는 `AsyncSession`, `user_id`는 `int`, `email`은 `str`, `User`는 Day04 ORM 회원 객체를 뜻한다. `values`는 Service가 검증된 요청으로 구성한 ORM 필드 매핑이다.

| 기능 | Repository | Service |
| --- | --- | --- |
| 목록 | `get_users(db) -> list[User]` | `get_users(db) -> list[UserResponse]` |
| 상세 | `get_user_by_id(db, user_id) -> User \| None` | `get_user(db, user_id) -> UserResponse` |
| 이메일 확인 | `get_user_by_email(db, email) -> User \| None` | 생성 및 이메일 수정 내부에서 사용 |
| 생성 | `create_user(db, values) -> User` | `create_user(db, payload: UserCreateRequest) -> UserResponse` |
| 수정 | `update_user(db, user, values) -> User` | `update_user(db, user_id, payload: UserUpdateRequest) -> UserResponse` |
| 삭제 | `delete_user(db, user) -> None` | `delete_user(db, user_id) -> None` |

Service는 상세·수정·삭제 대상이 없으면 회원 없음 예외를 발생시킨다. PATCH에서 이메일을 바꿀 때는 자기 자신의 기존 레코드를 중복으로 판단하지 않는다. Router의 핸들러명은 Service 함수명에 맞춘다. 함수 시그니처, 스키마 이름, 오류 타입은 파트별 개발을 시작하기 전에 확인한다.

## 4. 회원 데이터 계약

신규 스키마는 Day04 User ORM의 타입, 길이, enum, null 허용 여부와 기본값에 맞춘다. 실습 스키마의 `age`는 신규 회원 필드에 포함하지 않는다.

| 필드 | 생성 및 처리 기준 |
| --- | --- |
| `name`, `email`, `password` | 사용자 입력. `password`는 Service에서 해시 처리 후 `hashed_password`에 저장 |
| `phone_number` | 선택 입력안. DB의 null 허용 여부를 확인 |
| `gender`, `department` | 필수 입력. Day04 모델에 정의된 허용값 사용 |
| `role` | 서버가 `PENDING`을 부여하는 안. 기존 enum과 승인 흐름 확인 |
| `is_active` | 모델 또는 DB에 설정된 기본값 사용 |
| `id`, `created_at`, `updated_at` | Day04 모델과 마이그레이션에 정의된 자동 생성·갱신 규칙 사용 |

`UserCreateRequest`, `UserUpdateRequest`, `UserResponse`를 별도로 정의한다. PATCH는 실제로 전달된 필드만 적용한다. 명시적 `null`은 해당 필드의 스키마 및 DB가 허용할 때만 반영한다. `UserResponse`는 팀이 합의한 공개 필드만 명시적으로 선언하며 `password`와 `hashed_password`를 응답에 포함하지 않는다.

## 5. 개발 환경과 시작 전 확인

| 항목 | Day05 사전 점검 기준 |
| --- | --- |
| Python / uv | Python 3.14.6 관측, 프로젝트 요구사항 3.13 이상 / uv 0.13.10 |
| FastAPI / Pydantic | 0.135.3 / 2.12.5 |
| SQLAlchemy / Alembic / asyncmy | 2.0.49 / 1.18.4 / 0.2.11 |
| MySQL | Compose 이미지 `mysql:8.0`, 로그에서 8.0.46 및 포트 3306 확인 |
| Git | 로컬 `day05`가 `origin/day05`를 추적. 점검 당시 `day05`와 `main`의 시작 커밋은 `47661fb` |
| DB 상태 | Compose `healthy`, Alembic `current`와 `heads` 모두 `2e8404b01b74 (head)` |

프로젝트 루트에서 실행한다. 의존성은 저장소의 `pyproject.toml`과 `uv.lock`에 맞춘다. DB 접속값은 기존 `config.py`의 Settings가 읽는 로컬 `.env`에 설정하고 Git에 포함하지 않는다.

```bash
uv sync --locked
docker compose up -d mysql
docker compose ps
uv run --no-sync alembic current
uv run --no-sync alembic heads
uv run --no-sync fastapi dev app/main.py
```

Compose가 `starting`이면 상태를 다시 확인한다. 필요할 때 `docker compose logs --tail=30 mysql`로 기동 로그를 확인한다. `current`와 `heads`가 일치하면 해당 DB에 추가 마이그레이션을 적용할 필요가 없다. 리비전 확인은 실제 테이블 구조 검증과 별개다. 값이 다르면 접속 대상과 리비전 차이를 먼저 확인하고 팀장이 적용 여부를 결정한다.

서버 실행 후 [Swagger UI](http://127.0.0.1:8000/docs)에서 기존 경로와 신규 경로를 확인한다.

## 6. 역할 분담과 Git 절차

| 담당안 | 파일 또는 범위 | 작업 브랜치 |
| --- | --- | --- |
| 팀원 1 | `app/schemas/users.py` | `d5-user-schema` |
| 팀원 2 | `app/repositories/users.py` | `d5-user-repository` |
| 팀원 3 | `app/services/users.py` | `d5-user-service` |
| 팀원 4 | `app/apis/users.py` | `d5-user-api` |
| 팀장 | `app/main.py`, 공통 설정 및 의존성, 통합 테스트, `docs/` | `d5-api-integration` |

작업을 시작하기 전에 `git status --short`로 기존 변경 파일을 확인한다. 사전 점검 당시 `docs/D4_db_migration_prep.md`가 미추적 상태였다. 기존 문서를 보존하고 담당 파일만 스테이징한다.

로컬에 `day05`가 있으면 다음을 실행한다.

```bash
git status --short
git fetch origin
git switch day05
git pull --ff-only origin day05
```

로컬에 `day05`가 없으면 `git fetch origin` 이후 `git switch -c day05 --track origin/day05`로 생성한다. `git status`, `git branch -vv`로 현재 브랜치와 원격 추적 상태를 확인한다.

동기화된 `day05`에서 담당 브랜치를 만든다. 아래는 Schema 담당 예시다.

```bash
git switch -c d5-user-schema
# 담당 파일 구현 및 검증 후
git add app/schemas/users.py
git diff --cached --stat
git commit -m "feat: add user schemas"
git push -u origin d5-user-schema
```

개인 PR은 **base `day05`**, **compare 개인 작업 브랜치**, **reviewer 팀장**으로 설정한다. PR에 담당 파일, 계약 변경 사항, 실행한 검증을 적는다. `app/main.py`, `pyproject.toml`, `uv.lock`, 기존 ORM에 변경이 필요하면 팀장과 먼저 조율한다. 팀장이 개인 PR을 검토해 `day05`에 통합하고, 아래 확인을 마치면 **base `main`**, **compare `day05`**로 최종 PR을 만들어 병합한다.

## 7. 테스트와 완료 기준

Swagger UI와 로컬 MySQL을 사용한다. 테스트용 고유 이메일로 POST를 실행하고 응답의 ID를 이후 검증에 사용한다. 오류 케이스의 상태 코드는 2절 계약을 확정한 뒤 검증한다.

- [ ] Compose가 `healthy`이고 Alembic의 현재 리비전과 코드의 head가 일치한다.
- [ ] POST가 201을 반환하고 MySQL에 회원 행이 생성된다. DB의 `hashed_password` 값이 입력한 평문과 다르고, 응답에는 비밀번호 관련 필드가 없다.
- [ ] 목록·상세 GET이 200을 반환한다. 생성한 회원을 조회할 수 있고, 서버 프로세스를 재시작한 뒤에도 같은 DB에서 조회된다.
- [ ] PATCH가 200을 반환하고 DB에 변경이 반영된다. 전달하지 않은 필드는 기존 값을 유지한다.
- [ ] 동일 이메일 생성과 다른 회원 이메일로 변경 시 409를 확인한다. 실패한 쓰기가 데이터를 남기지 않고 후속 정상 요청이 처리된다.
- [ ] 필수 필드 누락 및 잘못된 입력은 422, 존재하지 않는 회원의 상세·수정·삭제는 404를 반환한다.
- [ ] DELETE가 본문 없이 204를 반환한다. 확정된 정책에 따라 DB 행 제거 또는 `is_active=false`와 이후 조회 동작을 검증한다.
- [ ] `/practice_api`의 기존 대표 요청·응답과 메모리 저장 동작이 유지된다. 신규 GET은 프런트엔드 catch-all 대신 회원 라우터에서 처리된다.
- [ ] 팀장이 `day05`에서 통합 결과와 PR 기록을 확인하고 최종 PR을 병합한다.

## 8. 팀에서 확정할 사항

| 항목 | 검토할 기준 |
| --- | --- |
| 과제 범위 및 경로 | 강사 명세와 `/api/v1/users`, CRUD 및 상태 코드의 일치 여부. 로그인·JWT·권한 제어 포함 여부 |
| 삭제 | Soft Delete(`is_active=false`)를 우선 검토. Hard Delete 요구 여부, 비활성 회원의 목록·상세·수정 처리, 반복 삭제, 이메일 재사용 규칙 결정 |
| 비밀번호 해시 | 사용 라이브러리와 알고리즘 확정. 공통 의존성이 필요하면 팀장이 `pyproject.toml`과 `uv.lock`을 함께 갱신 |
| 스키마 | `gender`·`department` enum, `role=PENDING` 가능 여부, `phone_number` 선택 입력, PATCH 허용 필드와 공개 응답 필드 확인 |
| DB 제약과 오류 | 이메일 고유 제약 유무 확인. 제약 변경이 필요하면 팀장이 마이그레이션 범위를 협의. 오류 타입 및 빈 PATCH 처리 합의 |
| 담당 및 호출 계약 | 파일 담당자와 3절의 함수 시그니처·반환값을 맞춘 뒤 개인 브랜치에서 작업 시작 |
