# 회원생성 API 명세서

## 1. API 개요

| 항목 | 내용 |
| --- | --- |
| API 이름 | 회원생성 API |
| 설명 | 신규 사용자의 정보를 입력받아 사용자 계정을 생성한다. |
| 엔드포인트(Endpoint) | `/api/v1/users` |
| 메서드(Method) | `POST` |
| 성공 코드 | `201 Created` |
| 인증 필요 여부 | N (교육용 로컬 CRUD 기준) |

## 2. 요청(Request)

### Headers

| Key | Value | 설명 |
| --- | --- | --- |
| Content-Type | application/json | JSON 형식의 회원생성 정보 전달 |

### 본문 필드 (`UserCreate`)

| 파라미터명 | 타입 | 필수(Y/N) | 설명 |
| --- | --- | --- | --- |
| email | string | Y | 사용자 이메일, 이메일 형식 검증, 최대 255자, 중복 불가 |
| password | string | Y | 사용자 비밀번호, 빈 문자열 불가, 저장 전 Argon2 해싱 처리 |
| name | string | Y | 사용자 이름, 빈 문자열 불가, 최대 20자 |
| phone_number | string | Y | 사용자 휴대폰 번호, 빈 문자열 불가, 최대 20자, 중복 불가 |
| gender | string(Enum) | Y | 성별: `M`, `F` |
| department | string(Enum) | Y | 소속 부서: `MEDICAL`, `DEV`, `RESEARCH` |

- gender, department에는 `app/models/users.py`에 정의된 기존 Enum의 값을 보낸다. Enum의 이름과 값이 같다(예: `DEV = "DEV"`). 대소문자가 다르면(예: `"dev"`) 422다.
- `role`, `is_active`, `id`, `created_at`, `updated_at`은 입력받지 않는다. 요청에 포함되어도 무시하고 서버에서 정한 값으로 저장한다. (Pydantic 기본 동작, 422로 거부할지 **팀장 확인 필요**)

### 요청 예시

```json
{
  "email": "example@example.com",
  "password": "Test1234!",
  "name": "홍길동",
  "phone_number": "01000000000",
  "gender": "M",
  "department": "MEDICAL"
}
```

### Path Parameters

해당 없음(N/A)

### Query Parameters

해당 없음(N/A)

## 3. 응답(Response)

### 성공

- 201 Created (`UserResponse`)

```json
{
  "id": 1,
  "email": "example@example.com",
  "name": "홍길동",
  "phone_number": "01000000000",
  "gender": "M",
  "department": "MEDICAL",
  "role": "PENDING",
  "is_active": true,
  "created_at": "2026-12-04T17:00:00",
  "updated_at": null
}
```

| 필드명 | 타입 | 설명 |
| --- | --- | --- |
| id | integer | 생성된 사용자의 고유 ID |
| email | string 또는 null | 사용자 이메일 |
| name | string 또는 null | 사용자 이름 |
| phone_number | string 또는 null | 사용자 휴대폰 번호 |
| gender | string(Enum) | 성별(M, F) |
| department | string(Enum) | 소속 부서(MEDICAL, DEV, RESEARCH) |
| role | string(Enum) | 사용자 권한(PENDING, STAFF, ADMIN) |
| is_active | boolean | 계정 활성화 여부 |
| created_at | string(datetime) | 사용자 계정 생성 일시 |
| updated_at | string(datetime) 또는 null | 사용자 정보 수정 일시 |

- 응답 형식은 팀 공통 `UserResponse`를 사용한다. `password`와 `hashed_password`는 포함하지 않는다.

### 응답 Headers

| Key | Value | 설명 |
| --- | --- | --- |
| Content-Type | application/json | JSON 형식의 응답 데이터 |

### 실패

#### 409 Conflict (이메일 중복)

이미 등록된 이메일로 회원생성을 요청한 경우

```json
{
  "detail": "이미 사용 중인 이메일입니다."
}
```

| 필드명 | 타입 | 설명 |
| --- | --- | --- |
| detail | string | 이메일 중복 오류 메시지 |

#### 409 Conflict (휴대폰 번호 중복)

이미 등록된 휴대폰 번호로 회원생성을 요청한 경우

```json
{
  "detail": "이미 사용 중인 휴대폰 번호입니다."
}
```

| 필드명 | 타입 | 설명 |
| --- | --- | --- |
| detail | string | 휴대폰 번호 중복 오류 메시지 |

- 이메일과 휴대폰 번호가 모두 중복이면 이메일을 먼저 검사하므로 이메일 중복 메시지를 반환한다.

#### 422 Unprocessable Entity (입력값 검증 실패)

필수 입력값 누락, 자료형 오류, 이메일 형식 오류, 빈 문자열, 문자열 길이 초과 또는 허용되지 않은 Enum 값이 입력된 경우

```json
{
  "detail": [
    {
      "type": "missing",
      "loc": ["body", "email"],
      "msg": "Field required"
      }
  ]
}
```

| 필드명 | 타입 | 설명 |
| --- | --- | --- |
| detail | array | 입력값 검증 오류 목록 |
| detail[].type | string | 오류 종류 (`missing`, `string_too_long`, `enum` 등) |
| detail[].loc | array | 오류가 발생한 필드 위치 |
| detail[].msg | string | 오류 내용 |

- 입력값 검증 오류 응답에는 비밀번호 원문 및 해시값을 포함하지 않는다.
- FastAPI 기본 검증 오류 응답에 입력값이 포함될 수 있으므로,
  민감정보 제거를 위한 공통 예외 처리 방식을 팀장과 협의한다.

#### 500 Internal Server Error (서버 내부 오류)

중복이 아닌 데이터베이스 오류 등 예상하지 못한 서버 오류가 발생한 경우

```
Internal Server Error
```

- FastAPI 기본 응답이며 본문은 JSON이 아닌 텍스트다.
- 내부 데이터베이스 오류 내용과 개인정보는 응답에 노출하지 않는다.
- 팀 공통 에러 처리기가 있으면 그 형식으로 바꾼다. **(팀장 확인 필요)**

## 4. 비즈니스 로직

1. 사용자로부터 회원생성 요청 데이터를 전달받는다.
2. FastAPI가 `UserCreate` Schema로 필수 입력값, 자료형, 이메일 형식, 빈 문자열, 문자열 길이, Enum 값을 검증한다. 실패하면 422를 반환하고 Service는 실행하지 않는다.
3. API가 기존 AsyncSession dependency를 통해
DB Session을 주입받고 Service에 전달한다.
트랜잭션은 Service 계층에서 관리한다.
4. Service가 `user_repository.get_user_by_email(db, data.email)`로 이메일 중복을 확인한다. 중복이면 Service에서 `DuplicateEmailError`를 발생시킨다.
5. Service가 `user_repository.get_user_by_phone_number(db, data.phone_number)`로 휴대폰 번호 중복을 확인한다. 중복이면 Service에서 `DuplicatePhoneNumberError`를 발생시킨다.
6. Service가 팀 공통 `hash_password(data.password)`로 비밀번호를 Argon2 방식으로 해싱한다.
7. Service가 User ORM 객체를 만든다.
   - 해시값은 `hashed_password` 컬럼에 저장한다.
   - `role`은 Service에서 `Role.PENDING`으로 반드시 지정한다. 모델에 role의 default가 없고 NOT NULL이라, 지정하지 않으면 저장이 실패한다.
   - `is_active`는 모델 default(`True`)로 저장된다.
   - 요청 데이터에 role, is_active가 있어도 사용하지 않는다.
8. Repository의 `create_user(db, user)`가 `db.add(user)` 후 필요하면 `flush`한다. Repository는 commit과 rollback을 하지 않는다.
9. Service가 `commit`한다.
10. 데이터베이스 저장(flush 또는 commit) 중 오류가 발생하면
    Service에서 rollback을 수행하고 오류 원인을 구분한다.
    - email Unique 제약조건 위반: DuplicateEmailError
    - phone_number Unique 제약조건 위반: DuplicatePhoneNumberError
    - 기타 데이터베이스 오류: 서버 내부 오류(500)
    - 동시 요청으로 사전 중복 검사를 통과한 경우에도
      DB Unique 제약조건 위반을 처리하여 중복 저장을 방지한다.
    - 실제 DB 제약조건 이름과 오류 메시지는 구현 및 테스트 단계에서 확인한다.
11. Service가 commit 후 refresh(user)를 수행하여
    DB에서 생성된 값을 조회하고 반환한다.
    - commit 완료 후 refresh에 실패하더라도 이미 완료된
      트랜잭션은 rollback으로 취소할 수 없다.
12. API가 `DuplicateEmailError`, `DuplicatePhoneNumberError`를 `HTTPException(409)`로 변환한다.
13. 성공하면 API가 공통 `UserResponse` 형식으로 HTTP 201을 반환한다.

## 5. 입력값 검증 및 제약조건

| 필드명 | 검증 및 제약조건 |
| --- | --- |
| email | 필수, 이메일 형식 검증, 최대 255자, 중복 불가 |
| password | 필수, 빈 문자열 불가, Argon2 해싱 후 저장 (최소 길이·복잡도 **팀장 합의 필요**) |
| name | 필수, 빈 문자열 불가, 최대 20자 |
| phone_number | 필수, 빈 문자열 불가, 최대 20자, 중복 불가 (세부 형식 **팀장 합의 필요**) |
| gender | 필수, 기존 Gender Enum 재사용 |
| department | 필수, 기존 Department Enum 재사용 |
| role | 입력받지 않음, 기존 Role Enum 재사용, 서버에서 `PENDING`으로 지정 |
| is_active | 입력받지 않음, 서버에서 `true`로 지정 |
| id | 데이터베이스에서 자동 생성 |
| created_at | 데이터베이스에서 자동 생성 |
| updated_at | 사용자 정보 수정 시 갱신 |

### 참고: 실제 ORM 정의 (`app/models/users.py`, revision `2e8404b01b74`)

| 컬럼 | ORM 타입 | NULL 허용 | Unique | default |
| --- | --- | --- | --- | --- |
| id | Integer, PK, autoincrement | N | - | DB 자동 증가 |
| email | String(255) | Y | Y | 없음 |
| hashed_password | String(255) | Y | - | 없음 |
| name | String(20) | Y | - | 없음 |
| phone_number | String(20) | Y | Y | 없음 |
| gender | Enum(Gender) | N | - | 없음 |
| department | Enum(Department) | N | - | 없음 |
| role | Enum(Role) | N | - | **없음** (Service에서 지정) |
| is_active | Boolean | N | - | `default=True`, `server_default="1"` |
| created_at | DateTime | N | - | `server_default=now()` |
| updated_at | DateTime | Y | - | 없음 (`onupdate=now()`, 가입 직후 null) |

## 6. 담당 파일 및 구현 범위

| 파일 | 함수 / 클래스 | 구현 내용 |
| --- | --- | --- |
| app/schemas/users.py | `UserCreate` | 회원생성 요청 Schema |
| app/repositories/users.py | `get_user_by_email(db, email)` | 이메일로 사용자 조회 (User 또는 None) |
| app/repositories/users.py | `get_user_by_phone_number(db, phone_number)` | 휴대폰 번호로 사용자 조회 (User 또는 None), 신규 함수 **(팀장 공유 필요)** |
| app/repositories/users.py | `create_user(db, user)` | 사용자 객체 add, 필요 시 flush |
| app/services/users.py | `create_user(db, data: UserCreate)` | 중복 검사, 비밀번호 해싱, commit, rollback, refresh |
| app/apis/users.py | `POST /api/v1/users` 라우트 함수 | Session 주입, Service 호출, 중복 예외를 409로 변환 |

- `get_user_by_phone_number`는 공통 Repository 인터페이스 표에 없는 신규 함수다. PATCH에서 휴대폰 번호를 수정할 때 중복 검사에도 재사용할 수 있다.

### 팀 공통 코드 재사용

| 파일 | 재사용 대상 | 담당 |
| --- | --- | --- |
| app/models/users.py | User, Gender, Department, Role | 기존 코드 |
| app/schemas/users.py | UserResponse | 팀장 |
| app/core/db/databases.py | `async_get_db` (AsyncSession dependency) | 기존 코드 |
| app/core/security.py | hash_password | 팀장 |
| app/core/exceptions.py | DuplicateEmailError, DuplicatePhoneNumberError | 팀장 |

## 7. 테스트 계획

| 번호 | 테스트 항목 | 예상 결과 | 결과 |
| --- | --- | --- | --- |
| 1 | 정상적인 회원생성 요청 | 201 Created | 미검증 |
| 2 | 기존 이메일로 회원생성 요청 | 409, 이메일 중복 메시지 | 미검증 |
| 3 | 기존 휴대폰 번호로 회원생성 요청 | 409, 휴대폰 번호 중복 메시지 | 미검증 |
| 4 | 이메일과 휴대폰 번호 모두 중복 | 409, 이메일 중복 메시지 | 미검증 |
| 5 | 필수 입력값 누락 | 422 | 미검증 |
| 6 | 잘못된 이메일 형식 입력 | 422 | 미검증 |
| 7 | 이름 최대 길이(20자) 초과 | 422 | 미검증 |
| 8 | 휴대폰 번호 최대 길이(20자) 초과 | 422 | 미검증 |
| 9 | 허용되지 않은 성별 입력 | 422 | 미검증 |
| 10 | 허용되지 않은 부서 입력 | 422 | 미검증 |
| 11 | 빈 비밀번호 입력 | 422 | 미검증 |
| 12 | 요청에 `"role": "ADMIN"`, `"is_active": false` 포함 | 201, 응답의 role은 `PENDING`, is_active는 `true` | 미검증 |
| 13 | 데이터베이스 저장 확인 | MySQL에 1건 저장 | 미검증 |
| 14 | 비밀번호 해싱 및 검증 | 평문과 다른 Argon2 해시값이 저장되며 verify_password 검증 성공 | 미검증 |
| 15 | 응답 내 비밀번호 및 해시값 확인 | 미포함 | 미검증 |
| 16 | 신규 사용자의 권한 확인 | PENDING | 미검증 |
| 17 | 신규 사용자의 활성화 상태 확인 | true | 미검증 |
| 18 | 동시 중복 생성 요청 | 한 건만 저장, 나머지 409 | 미검증 |
| 19 | 필수 입력 필드에 null 입력 | 422 | 미검증 |
| 20 | 이메일 최대 길이 초과 | 422 | 미검증 |
| 21 | 빈 이름 입력 | 422 | 미검증 |
| 22 | 빈 휴대폰 번호 입력 | 422 | 미검증 |
| 23 | 입력값 검증 실패 시 비밀번호 노출 여부 | 미포함 | 미검증 |
| 24 | 중복이 아닌 DB 저장 오류 발생 | 500, rollback 수행 | 미검증 |

- 현재 Docker 미설치로 전체 미검증이다. 공통 코드(`UserResponse`, `hash_password`, 공통 예외) 통합과 Docker 설치 후 Swagger-UI와 MySQL로 검증하고 결과 칸을 채운다.

## 8. 비고

- 기존 SQLAlchemy ORM 모델을 변경하지 않는다.
- Gender, Department, Role은 기존 ORM Enum을 재사용한다.
- ORM에서는 email, name, phone_number, hashed_password의 NULL을 허용하지만, 회원생성 API에서는 필수 입력으로 검증한다.
- 이메일과 휴대폰 번호에는 Unique 제약조건이 있다.
- 사전 중복 검사뿐 아니라 DB Unique 제약조건 위반도 중복 오류로 처리한다.
- 비밀번호 원문은 데이터베이스에 저장하거나 로그에 출력하지 않는다.
- 비밀번호 해시값은 `hashed_password` 컬럼에 저장하며, `password`와 `hashed_password`는 응답에 포함하지 않는다.
- `role`과 `is_active`는 사용자로부터 입력받지 않고 서버에서 설정한다.
- 응답에는 팀 공통 `UserResponse` Schema를 사용하며 별도의 응답 wrapper를 만들지 않는다.
- 데이터베이스 연결에는 기존 AsyncSession dependency를 사용한다.
- Repository 계층에서는 commit과 rollback을 하지 않고, 트랜잭션은 Service 계층에서 관리한다.
- 내부 데이터베이스 오류와 개인정보는 응답에 노출하지 않는다.
- 실제 개인정보가 아닌 가상의 테스트 데이터를 사용한다.
- 교육용 로컬 CRUD 기준이며, 실제 의료 서비스 배포에 필요한 인증·인가와 개인정보 보호는 별도로 구현해야 한다.

