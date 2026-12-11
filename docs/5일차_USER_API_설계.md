# Day05 — 회원 관리 API 통합 명세서

| 항목 | 내용 |
| --- | --- |
| 문서명 | Day05 — 회원 관리 API 통합 명세서 |
| 버전 | v1.1 (2026-12-11, Stage 5 로그인·인증 반영) |
| 상태 | Final |
| 목적 | 회원 CRUD의 요청·응답 계약과 최종 업무 정책을 한곳에서 확인한다. |
| 적용 범위 | v1.0: `/api/v1/users` 및 `/api/v1/users/{user_id}`의 5개 작업. v1.1: Stage 5 로그인·인증으로 추가된 9개 작업(§14) |
| 작성 기준 | `d5-final-validation`, 기준 커밋 `a98173f` 위의 최종 정책 구현 |
| 문서 관계 | 이 문서는 Day05 회원 API의 공식 통합 명세서다. 개별 명세서는 담당자별 구현과 검증 이력을 보존한다. |

> **v1.1 변경 안내 (2026-12-11, 팀장 MJY)**: Stage 5 로그인·인증(브랜치 `stage5-auth`)으로 로그인·토큰·내 정보·관리자 API가 추가되고, 기존 회원 API 일부가 바뀌었다. §1~§13은 Day05 제출 당시 내용을 그대로 두고, 바뀐 점은 [§14](#14-stage-5-로그인인증-추가-v11)에 모았다. 특히 **목록·상세·수정·삭제는 관리자 전용**, **탈퇴는 Soft Delete에서 실제 삭제로** 바뀌었다.

`Final`은 명세의 버전 상태다. 작성 시점의 최종 정책 변경은 `d5-final-validation`에서 검토한다. API 동작은 소스와 OpenAPI, 업무 정책은 확정된 팀 정책, 검증 결과는 실행 기록을 근거로 한다.

## 1. 개요

Day05에서는 회원 생성, 목록·상세 조회, 부분 수정, 탈퇴를 제공하는 FastAPI API를 구현한다. Pydantic v2는 요청과 응답의 구조를 다루고, SQLAlchemy의 비동기 ORM은 Python 객체와 MySQL 테이블을 연결한다. MySQL은 회원 행과 제약조건을 관리하며, Alembic은 DB 스키마 버전을 추적한다. 비밀번호는 pwdlib의 Argon2 방식으로 해싱한다.

```mermaid
flowchart LR
    Client["클라이언트"] --> Router["FastAPI Router"]
    Router --> Schema["Pydantic 요청 검증 및 응답 직렬화"]
    Schema --> Router
    Router --> Service["Service: 업무 규칙과 트랜잭션"]
    Service --> Repository["Repository: 조회 및 저장"]
    Repository --> ORM["SQLAlchemy AsyncSession 및 ORM"]
    ORM --> DB["MySQL users"]
    Migration["Alembic: 스키마 버전 관리"] --> DB
```

## 2. API 요약

| Method | Endpoint | 기능 | 정상 응답 | 주요 오류 |
| --- | --- | --- | --- | --- |
| POST | `/api/v1/users` | 회원 생성 | 201 | 409, 422, 500 |
| GET | `/api/v1/users` | 회원 목록 조회 | 200 | 422, 500 |
| GET | `/api/v1/users/{user_id}` | 회원 상세 조회 | 200 | 404, 422, 500 |
| PATCH | `/api/v1/users/{user_id}` | 회원 정보 수정 | 200 | 404, 409, 422, 500 |
| DELETE | `/api/v1/users/{user_id}` | 회원 탈퇴 | 204 | 404, 422, 500 |

## 3. 회원 데이터 모델

### DB 컬럼과 공통 응답

`UserResponse`는 ORM 속성에서 직렬화하며 아래에서 응답으로 표시한 **10개 키를 모두 반환**한다. Nullable인 응답 키는 값이 없으면 `null`이다. 요청에서 필드를 보내야 하는지는 다음 절의 Pydantic 규칙을 따른다.

| 필드 | DB 타입 | DB NULL | 생성 시 기본값 또는 지정 주체 | DB 제약 | API 노출 및 설명 |
| --- | --- | --- | --- | --- | --- |
| `id` | Integer | 불가 | DB 자동 증가 | PK | 상세·수정·탈퇴의 path parameter, 응답 integer |
| `email` | String(255) | 가능 | 없음 | UNIQUE | POST·PATCH 요청, 응답 string 또는 null |
| `name` | String(20) | 가능 | 없음 | 길이 20 | POST·PATCH 요청, 응답 string 또는 null |
| `phone_number` | String(20) | 가능 | 없음 | UNIQUE | POST·PATCH 요청, 응답 string 또는 null |
| `hashed_password` | String(255) | 가능 | Service가 Argon2 해시 저장 | 길이 255 | DB 전용. 요청·응답에서 제외 |
| `gender` | Enum | 불가 | 없음 | Gender | POST·PATCH 요청, 응답 enum |
| `department` | Enum | 불가 | 없음 | Department | POST 요청, 목록 query filter, 응답 enum |
| `role` | Enum | 불가 | DB 기본값 없음. 생성 Service가 `PENDING` 지정 | Role | 응답 enum |
| `is_active` | Boolean | 불가 | ORM `True`, DB `1` | NOT NULL | 응답 boolean. 계정 활성 여부 |
| `created_at` | DateTime | 불가 | DB `now()` | NOT NULL | 응답 datetime 문자열 |
| `updated_at` | DateTime | 가능 | 생성 직후 null, ORM UPDATE에서 `now()` | NULL 허용 | 응답 datetime 문자열 또는 null |

`password`는 POST·PATCH의 요청 전용 필드다. 평문을 DB에 저장하지 않으며, 정상 API 응답에는 평문과 해시를 모두 넣지 않는다. 확인한 개발 DB의 시간대는 UTC였으며 예시의 MySQL DateTime 응답에는 오프셋이 없다.

| 타입 | 허용값 |
| --- | --- |
| Gender | `M`, `F` |
| Department | `MEDICAL`, `DEV`, `RESEARCH` |
| Role | `PENDING`, `STAFF`, `ADMIN` |

`Role`은 권한 분류를 나타내는 Enum이다. `is_active`는 활성 여부를 나타내는 별도의 boolean이다.

## 4. 공통 업무 정책

1. POST의 비밀번호 검증 규칙을 PATCH에도 적용한다. 비밀번호 저장 또는 변경 시 Argon2로 해싱한다.
2. POST의 전화번호 검증 규칙을 PATCH에도 적용한다.
3. 상세 GET과 PATCH는 비활성 회원에게 `404`를 반환한다. 목록에는 활성 회원만 포함한다.
4. Soft Delete는 DB 행을 보존하고 `is_active=False`로 바꾼다. 재삭제는 `404`다. 탈퇴 회원의 이메일이나 전화번호를 재사용하면 `409`이며 DB UNIQUE 제약은 유지한다.
5. 회원 API의 업무 오류 메시지는 한국어로 반환한다. 공통 `422` 및 `500` 응답은 기존 계약을 따른다.

PATCH는 전달된 필드만 수정한다. 생략한 기저장 필드는 유지되고, 레거시 데이터는 조회 시 그대로 직렬화된다.

## 5. 공통 요청 검증

POST·PATCH의 JSON 본문은 모델에 선언된 필드만 허용한다.

| 필드 | POST | PATCH | 값의 검증 |
| --- | --- | --- | --- |
| `email` | 필수 | 선택 | `EmailStr`, 최대 255자 |
| `name` | 필수 | 선택 | 문자열 1~20자 |
| `password` | 필수 | 선택 | 문자열 8~128자, 공백만 입력 불가 |
| `phone_number` | 필수 | 선택 | 최대 20자, `^[0-9-]+$`. 숫자와 하이픈 허용, 빈 문자열·영문·공백 거부 |
| `gender` | 필수 | 선택 | Gender Enum |
| `department` | 필수 | 수정 불가 | Department Enum |

POST의 여섯 필드는 null을 허용하지 않는다. PATCH는 적어도 한 필드를 전달해야 하며, 생략은 기존 값 유지, 명시적 `null`과 빈 객체는 `422`다. `id`, `role`, `is_active`, `hashed_password`, 타임스탬프를 본문으로 지정할 수도 없다.

POST와 PATCH는 Pydantic `Annotated` 타입인 `Password`와 `PhoneNumber`를 공유한다. 필드 제약은 `Field`, 비밀번호 공백 검사는 `AfterValidator`, PATCH의 생략·null 구분은 모델 검증에서 처리한다.

## 6. API 상세

모든 예시는 가상 데이터다. 오류 본문은 [공통 오류 처리](#7-공통-오류-처리)를 따른다.

### API 1. 회원 생성

- **목적과 경로** — `POST /api/v1/users`로 신규 회원을 등록한다. Path 및 query parameter는 없다.
- **요청 본문** — `UserCreate` JSON. [공통 요청 검증](#5-공통-요청-검증)의 POST 필드 여섯 개가 모두 필요하다.
- **업무 처리** — 이메일, 전화번호 순으로 중복을 확인한다. 탈퇴 회원도 조회 대상이다. Service가 비밀번호를 해싱하고 `PENDING` 역할로 저장하며 ORM 기본값으로 활성화한다.
- **정상 및 오류 응답** — `201 Created`와 `UserResponse`. 중복 `409`, 검증 실패 `422`, 예상 밖 오류 `500`.
- **관련 검증** — DB 저장, 초기 상태, Argon2, 활성·탈퇴 회원 중복, 잘못된 입력의 안전한 `422`.

```http
POST /api/v1/users
Content-Type: application/json
```

```json
{
  "email": "sample@example.com",
  "password": "Example-Only-123",
  "name": "예시 회원",
  "phone_number": "010-0000-1234",
  "gender": "F",
  "department": "DEV"
}
```

```json
{
  "id": 101,
  "email": "sample@example.com",
  "name": "예시 회원",
  "phone_number": "010-0000-1234",
  "gender": "F",
  "department": "DEV",
  "role": "PENDING",
  "is_active": true,
  "created_at": "2026-12-04T10:00:00",
  "updated_at": null
}
```

### API 2. 회원 목록 조회

- **목적과 경로** — `GET /api/v1/users`로 활성 회원을 조회한다. Path parameter와 요청 본문은 없다.
- **Query Parameters** — `keyword`는 선택 문자열이며 제공 시 최소 1자다. `department`는 선택 Department Enum이다.
- **업무 처리** — 이름 또는 이메일을 `ILIKE` 부분 검색하고 부서는 정확히 일치시킨다. 두 조건을 함께 보내면 `활성 AND (이름 OR 이메일) AND 부서`를 적용한다.
- **정상 및 오류 응답** — `200 OK`와 `list[UserResponse]`. 일치하지 않으면 `200`과 `[]`. 잘못된 쿼리 `422`, 예상 밖 오류 `500`.
- **관련 검증** — 이름·이메일 검색, 부서 및 조합 필터, 빈 결과, 비활성 회원 제외.

```http
GET /api/v1/users?keyword=sample&department=DEV
```

```json
[
  {
    "id": 101,
    "email": "sample@example.com",
    "name": "예시 회원",
    "phone_number": "010-0000-1234",
    "gender": "F",
    "department": "DEV",
    "role": "PENDING",
    "is_active": true,
    "created_at": "2026-12-04T10:00:00",
    "updated_at": null
  }
]
```

### API 3. 회원 상세 조회

- **목적과 경로** — `GET /api/v1/users/{user_id}`로 활성 회원 한 명을 조회한다.
- **요청 명세** — Path의 `user_id`는 필수 정수다. Query parameter와 본문은 없다.
- **업무 처리** — Repository가 ID로 조회하고 Service가 회원 존재와 활성 여부를 판단한다.
- **정상 및 오류 응답** — `200 OK`와 단일 `UserResponse`. 미존재·비활성 `404`, 정수가 아닌 ID `422`, 예상 밖 오류 `500`.
- **관련 검증** — 정상 상세, 미존재·비활성 차단, 잘못된 ID, 민감정보 미노출.

```http
GET /api/v1/users/101
```

`200` 응답 예시는 API 1의 단일 `UserResponse` 객체와 같은 형식이다. 탈퇴한 회원을 조회한 경우의 응답은 다음과 같다.

```json
{"detail": "회원을 찾을 수 없습니다."}
```

### API 4. 회원 정보 수정

- **목적과 경로** — `PATCH /api/v1/users/{user_id}`로 활성 회원의 일부 필드를 수정한다.
- **요청 명세** — Path의 `user_id`는 필수 정수다. Query parameter는 없다. `UserUpdate` JSON은 [공통 요청 검증](#5-공통-요청-검증)의 PATCH 허용 필드를 사용한다.
- **업무 처리** — 미존재·비활성 회원을 차단한 뒤 전달된 필드만 반영한다. 새 이메일과 전화번호는 자기 자신을 제외해 중복 확인하며, 비밀번호를 전달하면 새 해시를 저장한다.
- **정상 및 오류 응답** — `200 OK`와 변경 후 `UserResponse`. 미존재·비활성 `404`, 중복 `409`, 잘못된 ID·본문 `422`, 예상 밖 오류 `500`.
- **관련 검증** — 생략 필드 유지, 한국어 업무 오류, 업데이트 시각·해시 갱신, 거부 요청의 DB 불변.

```http
PATCH /api/v1/users/101
Content-Type: application/json
```

```json
{"name": "수정된 예시 회원"}
```

```json
{
  "id": 101,
  "email": "sample@example.com",
  "name": "수정된 예시 회원",
  "phone_number": "010-0000-1234",
  "gender": "F",
  "department": "DEV",
  "role": "PENDING",
  "is_active": true,
  "created_at": "2026-12-04T10:00:00",
  "updated_at": "2026-12-04T11:00:00"
}
```

### API 5. 회원 탈퇴

- **목적과 경로** — `DELETE /api/v1/users/{user_id}`로 활성 회원을 Soft Delete한다.
- **요청 명세** — Path의 `user_id`는 필수 정수다. Query parameter와 본문은 없다.
- **업무 처리** — 존재하는 활성 회원을 찾아 `is_active=False`로 변경하고 커밋한다. DB 행과 이메일·전화번호는 보존한다.
- **정상 및 오류 응답** — `204 No Content`이며 본문은 **0바이트**다. 미존재·재삭제 `404`, 잘못된 ID `422`, 예상 밖 오류 `500`.
- **관련 검증** — 빈 응답, 행 및 상태, 수정 시각 갱신, 재삭제 `404`, 이후 목록 제외·상세 `404`.

```http
DELETE /api/v1/users/101
```

```http
HTTP/1.1 204 No Content
```

## 7. 공통 오류 처리

| HTTP 상태 | 조건 | `detail` |
| --- | --- | --- |
| 404 | 상세·수정·탈퇴 대상이 미존재 또는 비활성 | `회원을 찾을 수 없습니다.` |
| 409 | 이메일 중복 | `이미 사용 중인 이메일입니다.` |
| 409 | 전화번호 중복 | `이미 사용 중인 휴대폰 번호입니다.` |
| 409 | PATCH 중 MySQL 중복 오류 1062 | `이미 사용 중인 회원 정보입니다.` |
| 422 | 본문·path·query 검증 실패 | `type`, `loc`, `msg`만 담은 오류 객체 배열 |
| 500 | 응답 시작 전 미처리 서버·DB 오류 | `서버 내부 오류가 발생했습니다.` |

업무 오류는 `{"detail": "메시지"}` 형식이다. POST에서 이메일과 전화번호가 모두 중복이면 이메일을 먼저 검사한다. 422 처리기는 요청 본문, 입력값, 검증 컨텍스트를 제외하고 알려진 위치와 고정 메시지를 사용한다. 임의의 추가 키 이름은 가려서 반환한다. 500 응답에는 내부 DB 오류, SQL 파라미터와 민감정보가 포함되지 않는다.

```json
{
  "detail": [
    {"type": "missing", "loc": ["body", "email"], "msg": "Field required"}
  ]
}
```

```json
{"detail": "서버 내부 오류가 발생했습니다."}
```

## 8. 회원 생명주기와 Soft Delete

> **v1.1**: Stage 5 ②-0에서 탈퇴·삭제는 **실제 삭제**로 바뀌었다. 아래는 Day05 당시 정책이다. 현재 정책은 §14-3 참고.

공식 REQ-USER-009는 탈퇴 시 회원 관련 DB 정보의 즉시 삭제를 요구한다. 현재 구현은 `is_active=False`를 적용한다. 이 차이에 대한 팀·멘토 승인 여부는 미확정이다.

```mermaid
flowchart TD
    Create["POST 생성: role=PENDING, is_active=true"] --> Active["활성 회원"]
    Active --> Get["목록·상세 조회 가능"]
    Active --> Patch["PATCH 부분 수정"]
    Patch --> Active
    Active --> Delete["DELETE Soft Delete"]
    Delete --> Inactive["비활성: is_active=false, DB 행 유지"]
    Inactive --> Hidden["목록 제외, 상세·PATCH·재삭제 404"]
    Inactive --> Reserved["같은 이메일 또는 전화번호로 POST 시 409"]
```

탈퇴는 `is_active`의 변화다. Role의 변경이나 계정 재활성화 경로는 이 API에 구현돼 있지 않다.

## 9. DB 및 계층별 구성

> **v1.1**: 현재 Alembic head는 `7c3e1a9d5b20`(Stage 5 ②-0, `xray_images.uploader_id` NULL 허용 + `ON DELETE SET NULL`)이다. 인증 계층은 §14-4 참고.

| 구성 | 역할 |
| --- | --- |
| API Router | 하나의 회원 라우터에 경로와 상태 코드를 등록하고 업무 예외를 HTTP 응답으로 변환 |
| Pydantic Schema | 입력 검증과 공통 `UserResponse` 직렬화 |
| Service | 활성 여부·중복 판단, 해싱, 쓰기 트랜잭션의 commit·rollback |
| Repository | SQLAlchemy 조회·add·flush. 공통 ID 조회는 활성 여부와 무관하게 조회 |
| DB Session | `async_get_db`가 요청에 `AsyncSession`을 주입하고 컨텍스트 종료 시 닫음 |
| MySQL·ORM | `users` 행 보존. 이메일과 전화번호에 각각 UNIQUE 적용 |
| Alembic | 확인된 `current`·`heads`는 `2e8404b01b74` |
| 공통 예외 처리 | 요청 검증 오류 처리기와 미처리 HTTP 오류를 처리하는 ASGI 미들웨어 |

Soft Delete 이후에도 두 식별자 값과 DB 행이 그대로 남는다. Service의 중복 조회에 비활성 행도 포함되고, DB UNIQUE는 활성 상태와 무관하게 적용된다.

## 10. 테스트 및 품질 검증

> **v1.1**: 아래는 Day05 당시 집계다. Stage 5 종료 시점 자동화 테스트는 §14-5 참고.

| 검증 범위 | PASS | FAIL | BLOCKED | NOT TESTED |
| --- | ---: | ---: | ---: | ---: |
| 기존 자동화 테스트 | 15 | 0 | 0 | 0 |
| 신규 자동화 테스트 | 10 | 0 | 0 | 0 |
| 실제 MySQL 검증 | 50 | 0 | 0 | 1 |
| 합계 | 75 | 0 | 0 | 1 |

자동화는 테스트 메서드 수, 실제 MySQL 검증은 일회성 실행 스크립트의 개별 검증 항목 수다. 합계는 서로 다른 단위의 실행 기록을 더한 수치이며 코드 커버리지로 해석할 수 없다.

| 검증 범위 | 확인 결과 |
| --- | --- |
| 검증 규칙 통일 | 자동화에서 POST·PATCH 길이 경계 및 형식 비교. MySQL에서 잘못된 요청 `422`, 수정 생략 시 기존 값 유지 |
| 비활성 PATCH | 모의 Service 테스트에서 쓰기 미호출, 실제 MySQL에서 `404`와 행 불변 확인 |
| 탈퇴 정보 재사용 및 업무 오류 언어 | 이메일만·전화번호만·둘 다 `409` 및 신규 행 미생성. `404`·`409`의 한국어 문구 확인 |
| CRUD 및 회귀 | 생성·조회·수정·탈퇴 성공과 오류, 목록 검색·필터, Practice 정상·오류 경로 확인 |
| 민감정보 보호 | 비밀번호 Argon2 저장, 정상 응답과 422에 원문·해시 미노출. 모의 DB 예외에서 고정 500 JSON 확인 |

MySQL 실행 식별자는 `98234efc85`다. 가상 ID `6`은 Soft Delete, ID `7`은 활성 상태로 보존했다. 기존 ID `3`, `4`, `5`는 수정하지 않았다.

## 11. 실행 및 테스트

프로젝트 루트에서 실행한다. `pyproject.toml`의 요구사항은 Python 3.13 이상이다. 로컬 DB 연결 설정과 실행 중인 MySQL을 확인한 뒤 API를 실행한다. 이미 실행 중인 서버는 그대로 사용할 수 있다.

```sh
uv sync
docker compose ps mysql
uv run alembic current
uv run alembic heads
uv run uvicorn app.main:app --reload
```

기본 포트로 실행한 Swagger UI는 [localhost의 /docs](http://127.0.0.1:8000/docs)에서 접근한다. macOS에서 검증한 자동화 테스트 명령은 다음과 같다.

```sh
.venv/bin/python -B -m unittest discover -s tests -v
```

## 12. 참고 명세와 기여

| API | 보존된 개별 명세 | 확인된 담당자 및 이력 |
| --- | --- | --- |
| 생성 | [회원 생성](api_specs/user_create.md) | `wltnkwon`, 생성 API 커밋 `b57eb02`, PR #24 |
| 목록 | [회원 목록](api_specs/user_list.md) | 신애(`yeon080`), GET 커밋 `654a40d`, `20519e4`, PR #23·#26 |
| 상세 | [회원 상세](api_specs/user_detail.md) | 신애(`yeon080`), 공통 응답과 상세 조회, PR #23·#26 |
| 수정 | [회원 수정](api_specs/user_update.md) | 지윤, PATCH 커밋 `df2b309`, PR #19 |
| 탈퇴 | [회원 탈퇴](api_specs/user_delete.md) | 지혜, DELETE·Soft Delete 커밋 `637b596`, `dc359eb`, PR #20 |

공통 예외 처리 PR #25와 GET 통합 PR #26의 이력이 포함된 코드를 기준으로 작성했다. 개별 문서의 초기 가정과 시험 기록은 당시 개발 이력으로 보존한다.

## 13. 알려진 제한사항

> **v1.1**: 마지막 항목의 "인증·인가"는 Stage 5에서 구현했다(§14). 나머지 항목은 그대로다.

- 실제 DB 장애 유도는 미실시했다. 500 계약은 모의 DB 예외로 검증했다.
- 실제 MySQL 50개 검증은 일회성 실행 스크립트 결과다. 저장소에서 반복 실행할 수 있는 자동화 명령은 격리 테스트를 실행한다.
- 레거시 저장값에 대한 소급 검증과 정정은 적용하지 않는다.
- 페이지네이션, 정렬 옵션, 인증·인가, 계정 재활성화는 현재 회원 API에서 제공하지 않는다.
- 검증 집계는 로컬 실행 기록이다. 작성 시점에 이 변경의 GitHub CI 결과는 없다.

## 14. Stage 5 로그인·인증 추가 (v1.1)

Stage 5 공식 요구사항 중 Day05에 구현하지 못한 로그인·인증을 팀장이 `stage5-auth` 브랜치에서 ①~⑥ 순서로 진행했다(2026-12-09~11). 단계별 결정과 검증은 설계 문서가 원본이고, 이 절은 요약이다.

### 14-1. 추가된 API (9개)

| Method | Endpoint | 기능 | 요구사항 | 인증 | 정상 응답 | 주요 오류 | 명세 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| POST | `/api/v1/users/login` | 로그인 (form: `username`=이메일, `password`) | REQ-USER-002 | 없음 | 200 | 401, 422 | [user_login](api_specs/user_login.md) |
| POST | `/api/v1/users/refresh` | access token 재발급 (refresh 쿠키) | NFR-USER-001 | 쿠키 | 200 | 401 | [user_refresh](api_specs/user_refresh.md) |
| POST | `/api/v1/users/logout` | 로그아웃 (refresh 쿠키 삭제) | REQ-USER-003 | 없음 | 204 | — | [user_logout](api_specs/user_logout.md) |
| GET | `/api/v1/users/me` | 내 정보 조회 | REQ-USER-006 | 로그인 | 200 | 401 | [user_me](api_specs/user_me.md) |
| PATCH | `/api/v1/users/me` | 내 정보 수정 (부서·휴대폰) | REQ-USER-007 | 로그인 | 200 | 401, 409, 422 | [user_me_update](api_specs/user_me_update.md) |
| PATCH | `/api/v1/users/me/password` | 비밀번호 변경 (현재 비밀번호 확인) | REQ-USER-008 | 로그인 | 204 | 400, 401, 422 | [user_me_password](api_specs/user_me_password.md) |
| DELETE | `/api/v1/users/me` | 회원 탈퇴 (실제 삭제) | REQ-USER-009 | 로그인 | 204 | 401 | [user_me_delete](api_specs/user_me_delete.md) |
| GET | `/api/v1/admin/users` | 관리자 회원 목록 (`query`·`department`) | REQ-USER-004 | ADMIN | 200 | 401, 403, 422 | [admin_user_list](api_specs/admin_user_list.md) |
| PATCH | `/api/v1/admin/users/role` | 회원 권한 변경 | REQ-USER-005 | ADMIN | 200 | 400, 401, 403, 404, 422 | [admin_user_role](api_specs/admin_user_role.md) |

### 14-2. 바뀐 기존 API

| Method | Endpoint | Day05 (v1.0) | 현재 (v1.1) | 단계 |
| --- | --- | --- | --- | --- |
| POST | `/api/v1/users` | 공개 | 변경 없음 (회원가입, 공개) | — |
| GET | `/api/v1/users` | 공개 | **ADMIN 전용** (401·403 추가) | ⑥ |
| GET | `/api/v1/users/{user_id}` | 공개 | **ADMIN 전용** | ④ |
| PATCH | `/api/v1/users/{user_id}` | 공개 | **ADMIN 전용** | ④ |
| DELETE | `/api/v1/users/{user_id}` | 공개, Soft Delete | **ADMIN 전용, 실제 삭제** | ②-0·④ |

목록은 `id` 오름차순으로 정렬한다(④). 처리·응답 형식은 그대로다.

### 14-3. 핵심 정책

| 항목 | 정책 |
| --- | --- |
| 토큰 | PyJWT, HS256. access token 30분(응답 본문, `Authorization: Bearer`), refresh token 7일(HttpOnly 쿠키, `path=/api/v1/users`, DB 미저장). refresh 때 재발급하지 않음 |
| 비밀키 | `JWT_SECRET_KEY`는 개발용 기본값이 있고 `.env`로 덮어쓴다. 배포 시 반드시 변경(README) |
| 401·403 | 토큰 없음·만료·탈퇴 회원은 401 `인증 정보가 유효하지 않습니다.`, 권한 부족은 403 `권한이 없습니다.`. 권한은 요청마다 DB에서 읽는다 |
| 권한 | 가입 시 `PENDING`(로그인은 허용). 관리자가 `STAFF`·`ADMIN`으로 승인. 첫 ADMIN은 SQL로 지정(README) |
| 환자·진료기록·예측 권한 (⑤) | 환자 등록·진료기록 등록은 의료인(부서 `MEDICAL`인 STAFF, 또는 ADMIN). 나머지 8개는 STAFF·ADMIN. PENDING은 403 |
| 진료기록 업로더 (⑤) | 임시 Form 필드 `uploader_id`를 없애고 로그인 사용자로 저장 |
| 내 정보 수정 | 부서·휴대폰만. **STAFF가 부서를 실제로 바꾸면 `PENDING`으로 돌아가 재승인**(⑤ 결정 4-B). ADMIN·PENDING은 권한 유지 |
| 비밀번호 변경 | 현재 비밀번호가 틀리면 400(401이면 프론트가 로그아웃시키므로). 현재와 같은 비밀번호도 허용 |
| 탈퇴·삭제 (②-0) | `users` 행을 실제로 삭제한다. 업로드한 X-ray는 남기고 `uploader_id`만 NULL(마이그레이션 `7c3e1a9d5b20`). 삭제 후 같은 이메일·전화번호로 다시 가입할 수 있다 |
| 관리자 권한 변경 | 본인 권한 변경은 400. 다른 ADMIN 강등·PENDING으로 변경 허용 |
| 프론트 (⑥) | 임시 로그인(`USE_TEMP_USER`, `setTempUser`)을 제거하고 실제 로그인·refresh 흐름만 사용 |

**설계 예외**: 공식 ERD는 `xray_images.uploader_id`가 NOT NULL이지만, REQ-USER-009(탈퇴 시 즉시 삭제)를 지키기 위해 NULL 허용으로 바꿨다. 과제 질의 게시판에 질문했다(답변 대기).

### 14-4. 구성

| 구성 | 파일 |
| --- | --- |
| 토큰 생성·검증, 비밀번호 해싱 | `app/core/security.py` |
| 현재 사용자·권한 의존성 (`get_current_user`, `require_roles`, `require_admin`, `require_staff`, `require_medical_staff`) | `app/core/auth.py` |
| 로그인·토큰·내 정보 API | `app/apis/auth.py`, `app/services/auth.py`, `app/services/me.py` |
| 관리자 API | `app/apis/admin.py`, `app/services/admin.py` |
| 프론트 | `static/app.js`(`checkAuth`·refresh), `static/apis.js`(401 → refresh 재시도), `static/pages.js` |

### 14-5. 단계와 검증

| 단계 | 내용 | 설계 문서 | 자동 테스트 | 수동 확인 |
| --- | --- | --- | --- | --- |
| ① | 로그인 + 토큰 + 현재 사용자 의존성 + `GET /users/me` | [01](stage5_auth/01_로그인_토큰_설계.md) | 50 | Swagger·curl·브라우저 PASS |
| ② | 실제 삭제 전환(②-0), 내 정보 수정·비밀번호 변경·탈퇴 | [02](stage5_auth/02_내정보_탈퇴_설계.md) | 68 | PASS |
| ③ | 로그아웃·refresh | [03](stage5_auth/03_로그아웃_refresh_설계.md) | 74 | curl·브라우저 PASS |
| ④ | 관리자 회원 목록·권한 변경, 기존 `/users/{user_id}` 관리자 전용 | [04](stage5_auth/04_관리자_설계.md) | 97 | Swagger·브라우저 11개 PASS |
| ⑤ | 환자·진료기록·AI 예측 권한, `uploader_id` 교체, 부서 변경 재승인 | [05](stage5_auth/05_환자_진료기록_권한_설계.md) | 109 | H-1~H-10 PASS |
| ⑥ | 프론트 임시 로그인 제거, `GET /users` 관리자 전용, README 안내 | 없음 (이 절에 기록) | 110 | S-1~S-5 PASS |

자동 테스트 수는 각 단계 종료 시점의 전체 테스트 수다(`uv run --no-sync python -B -m unittest discover -s tests -v`). 테스트는 모의 DB 세션을 쓰며 MySQL을 기동하지 않는다.

**⑥ 기록 (설계 문서 생략, 2026-12-11 결정)**

| # | 결정 | 내용 |
| --- | --- | --- |
| 1 | 임시 로그인 코드 삭제 | `static/app.js`의 안내 주석, `USE_TEMP_USER`, `setTempUser()`, `checkAuth()` 임시 블록 |
| 2 | `GET /users` ADMIN 전용 | 프론트에서 부르는 곳이 `setTempUser`뿐이었고, 회원 개인정보 목록이라 공개할 이유가 없음. 화면의 회원 관리는 `GET /admin/users` 사용 |
| 3 | `POST /users` 공개 유지 | 회원가입 |
| 4 | 테스트 | `test_admin.py`의 `test_list_and_signup_stay_public`을 `test_list_is_admin_only`(401·403·200)와 `test_signup_stays_public`으로 나눔 |
| 5 | README | `JWT_SECRET_KEY` 배포 시 변경 안내, "로컬에서 화면을 처음 쓰는 순서"와 권한별 기능 표 |
| 7 | 문서 | `api_specs/user_list.md` 변경 안내. 5~8일차 공식 문서는 v1.1 변경 안내로 반영 |

| ⑥ 수동 확인 | 결과 |
| --- | --- |
| S-1 로그아웃 상태 새로고침 | 임시 사용자 없이 로그인 전 화면 |
| S-2 STAFF 로그인 → 환자 목록 | 정상 |
| S-3 ADMIN 로그인 → 회원 관리 | 정상 |
| S-4 `GET /api/v1/users` | 토큰 없이 401, ADMIN 200 |
| S-5 회원가입 | 정상, 가입 직후 PENDING |

### 14-6. 남은 제한사항

- 로그아웃은 서버에서 토큰을 무효화하지 않는다(쿠키만 삭제, 이미 발급된 access token은 만료까지 유효).
- 422 오류의 `loc`에서 `username`·`new_role` 값이 가려지는 동작, Swagger의 401·403 응답 문서화는 후속 후보다.
- 화면 시각이 9시간 이르게 표시되는 문제(Day08 기록)는 그대로다.
