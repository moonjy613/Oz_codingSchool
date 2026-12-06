# 회원생성 API 명세서

> 본 문서는 Day05 개별 API 구현 및 검증 기록입니다. 최신 계약은 [Day05 회원 관리 API 통합 명세서](../5일차_USER_API_설계.md)를 참고해 주세요.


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
| password | string | Y | 사용자 비밀번호, 8자 이상 128자 이하, 빈 문자열·공백만 입력 불가, 저장 전 Argon2 해싱 처리 |
| name | string | Y | 사용자 이름, 빈 문자열 불가, 최대 20자 |
| phone_number | string | Y | 사용자 휴대폰 번호, 숫자와 하이픈(`-`)만 허용, 빈 문자열·공백 불가, 최대 20자, 중복 불가 |
| gender | string(Enum) | Y | 성별: `M`, `F` |
| department | string(Enum) | Y | 소속 부서: `MEDICAL`, `DEV`, `RESEARCH` |

- gender, department에는 `app/models/users.py`에 정의된 기존 Enum의 값을 보낸다. Enum의 이름과 값이 같다(예: `DEV = "DEV"`). 대소문자가 다르면(예: `"dev"`) 422다.
- 정의되지 않은 필드가 포함되면 422로 거부한다. `UserCreate`에 `ConfigDict(extra="forbid")`를 적용한다.
  - 예: `role`, `is_active`, `id`, `created_at`, `updated_at`
  - 사용자 요청으로 초기 권한과 활성화 상태를 지정할 수 없다.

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

필수 입력값 누락, 자료형 오류, 이메일 형식 오류, 빈 문자열, 공백만 입력, 문자열 길이 위반, 허용되지 않은 문자(휴대폰 번호), 허용되지 않은 Enum 값, 정의되지 않은 필드가 입력된 경우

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

정의되지 않은 필드가 포함된 경우의 예시

```json
{
  "detail": [
    {
      "type": "extra_forbidden",
      "loc": ["body", "role"],
      "msg": "Extra inputs are not permitted"
    }
  ]
}
```

| 필드명 | 타입 | 설명 |
| --- | --- | --- |
| detail | array | 입력값 검증 오류 목록 |
| detail[].type | string | 오류 종류 (`missing`, `string_too_short`, `string_too_long`, `string_pattern_mismatch`, `enum`, `extra_forbidden` 등) |
| detail[].loc | array | 오류가 발생한 필드 위치 |
| detail[].msg | string | 오류 내용 |

- 검증 오류 응답은 팀 공통 예외 처리기(팀장 구현)를 통해 `type`, `loc`, `msg`만 포함한다.
- `input` 등 민감정보가 노출될 수 있는 필드는 제외한다. 비밀번호 원문과 해시값은 응답과 로그에 포함하지 않는다.

#### 500 Internal Server Error (서버 내부 오류)

중복이 아닌 데이터베이스 오류 등 예상하지 못한 서버 오류가 발생한 경우

```json
{
  "detail": "서버 내부 오류가 발생했습니다."
}
```

| 필드명 | 타입 | 설명 |
| --- | --- | --- |
| detail | string | 서버 내부 오류 메시지 |

- 팀 공통 JSON 오류 응답 형식이며, 공통 예외 처리기는 팀장이 구현한다.
- 내부 데이터베이스 오류 메시지와 개인정보는 응답에 포함하지 않는다.

## 4. 비즈니스 로직

1. 사용자로부터 회원생성 요청 데이터를 전달받는다.
2. FastAPI가 `UserCreate` Schema로 필수 입력값, 자료형, 이메일 형식, 빈 문자열·공백, 문자열 길이, 휴대폰 번호 허용 문자, Enum 값, 정의되지 않은 필드를 검증한다. 실패하면 422를 반환하고 Service는 실행하지 않는다.
3. API가 기존 AsyncSession dependency(`async_get_db`)를 통해 DB Session을 주입받고 Service에 전달한다. 트랜잭션은 Service 계층에서 관리한다.
4. Service가 `user_repository.get_user_by_email(db, data.email)`로 사용자를 조회한다. 조회 결과가 있으면 Service에서 `DuplicateEmailError`를 발생시킨다.
5. Service가 `user_repository.get_user_by_phone_number(db, data.phone_number)`로 사용자를 조회한다. 조회 결과가 있으면 Service에서 `DuplicatePhoneNumberError`를 발생시킨다.
6. Service가 팀 공통 `hash_password(data.password)`로 비밀번호를 Argon2 방식으로 해싱한다.
7. Service가 User ORM 객체를 만든다.
   - 해시값은 `hashed_password` 컬럼에 저장한다.
   - `role`은 Service에서 `Role.PENDING`으로 반드시 지정한다. 모델에 role의 default가 없고 NOT NULL이라, 지정하지 않으면 저장이 실패한다.
   - `is_active`는 모델 default(`True`)로 저장된다.
8. Repository의 `create_user(db, user)`가 `db.add(user)` 후 필요하면 `flush`한다. Repository는 commit과 rollback을 하지 않는다.
9. Service가 `commit`한다.
10. 데이터베이스 저장(flush 또는 commit) 중 오류가 발생하면 Service에서 rollback을 수행하고 오류 원인을 구분한다.
    - email Unique 제약조건 위반: `DuplicateEmailError` (409)
    - phone_number Unique 제약조건 위반: `DuplicatePhoneNumberError` (409)
    - 기타 데이터베이스 오류: 서버 내부 오류 (500)
    - 모든 IntegrityError를 중복 오류로 처리하지 않고, 실제 제약조건 위반 원인을 확인해 409와 500을 구분한다.
    - 동시 요청으로 사전 중복 검사를 통과한 경우에도 DB Unique 제약조건 위반을 처리하여 중복 저장을 방지한다.
    - 확인한 MySQL 오류 형식: `(1062, "Duplicate entry '...' for key 'users.email'")`, `(1062, "Duplicate entry '...' for key 'users.phone_number'")`. Service는 오류 번호 1062와 메시지 끝의 키 이름으로 원인을 구분한다.
11. Service가 commit 후 `refresh(user)`를 수행하여 DB에서 생성된 값을 조회하고 반환한다.
    - commit 완료 후 refresh에 실패하더라도 이미 완료된 트랜잭션은 rollback으로 취소할 수 없다.
12. API가 `DuplicateEmailError`, `DuplicatePhoneNumberError`를 `HTTPException(409)`로 변환한다.
13. 성공하면 API가 공통 `UserResponse` 형식으로 HTTP 201을 반환한다.

## 5. 입력값 검증 및 제약조건

| 필드명 | 검증 및 제약조건 |
| --- | --- |
| email | 필수, 이메일 형식 검증, 최대 255자, 중복 불가 |
| password | 필수, 8자 이상 128자 이하, 빈 문자열·공백만 입력 불가, 영문·숫자·특수문자 조합 검증 없음, Argon2 해싱 후 저장 |
| name | 필수, 빈 문자열 불가, 최대 20자 |
| phone_number | 필수, 숫자와 하이픈(`-`)만 허용, 영문자·빈 문자열·공백 불가, 최대 20자, 중복 불가 |
| gender | 필수, 기존 Gender Enum 재사용 |
| department | 필수, 기존 Department Enum 재사용 |
| role | 입력받지 않음(포함 시 422), 기존 Role Enum 재사용, 서버에서 `PENDING`으로 지정 |
| is_active | 입력받지 않음(포함 시 422), ORM default `True` 사용 |
| id | 입력받지 않음(포함 시 422), 데이터베이스에서 자동 생성 |
| created_at | 입력받지 않음(포함 시 422), 데이터베이스에서 자동 생성 |
| updated_at | 입력받지 않음(포함 시 422), 사용자 정보 수정 시 갱신 |

- 비밀번호와 휴대폰 번호 검증 기준은 POST와 PATCH에서 동일하게 사용한다. PATCH에서 생략한 필드는 기존 값을 유지하며, 명시적 null은 422를 반환한다.
- 탈퇴 회원의 이메일 또는 휴대폰 번호도 재사용할 수 없다. 하나만 중복되거나 둘 다 중복되어도 409이며, 둘 다 중복이면 이메일 오류를 반환한다. DB의 각 UNIQUE 제약조건을 유지한다.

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

- ORM의 nullable 설정과 API 요청의 필수 입력값은 별개로 관리한다. 기존 ORM과 Migration은 변경하지 않는다.

## 6. 담당 파일 및 구현 범위

| 파일 | 함수 / 클래스 | 구현 내용 |
| --- | --- | --- |
| app/schemas/users.py | `UserCreate` | 회원생성 요청 Schema (`extra="forbid"`) |
| app/repositories/users.py | `get_user_by_email(db, email)` | 이메일로 사용자 조회 (User 또는 None) |
| app/repositories/users.py | `get_user_by_phone_number(db, phone_number)` | 휴대폰 번호로 사용자 조회 (User 또는 None) |
| app/repositories/users.py | `create_user(db, user)` | 사용자 객체 add, 필요 시 flush |
| app/services/users.py | `create_user(db, data: UserCreate)` | 중복 판단 및 예외 발생, 비밀번호 해싱, commit, rollback, refresh |
| app/apis/users.py | `POST /api/v1/users` 라우트 함수 | Session 주입, Service 호출, 중복 예외를 409로 변환 |

- Repository는 데이터 조회와 객체 추가만 수행한다. 중복 여부 판단과 예외 발생은 Service에서 처리한다.
- `get_user_by_email`, `get_user_by_phone_number`는 POST와 PATCH에서 재사용한다. 중복되는 Repository 함수는 통합 시 팀장이 정리한다.

### 팀 공통 코드 재사용 (팀장 통합 예정)

| 파일 | 재사용 대상 |
| --- | --- |
| app/models/users.py | User, Gender, Department, Role (기존 코드) |
| app/core/db/databases.py | `async_get_db` (기존 코드) |
| app/schemas/users.py | UserResponse |
| app/core/security.py | hash_password, verify_password |
| app/core/exceptions.py | DuplicateEmailError, DuplicatePhoneNumberError |
| 공통 예외 처리기 | 422 응답 민감정보 제외, 500 공통 JSON 응답 |

- 공통 코드가 반영되기 전에는 합의된 함수명 기준으로 구현하고, 반영 후 최신 day05를 병합해 테스트한다.

## 7. 테스트 계획

| 번호 | 테스트 항목 | 예상 결과 | 결과 |
| --- | --- | --- | --- |
| 1 | 정상적인 회원생성 요청 | 201 Created | 통과 (201) |
| 2 | 기존 이메일로 회원생성 요청 | 409, 이메일 중복 메시지 | 통과 (409, 이메일 메시지) |
| 3 | 기존 휴대폰 번호로 회원생성 요청 | 409, 휴대폰 번호 중복 메시지 | 통과 (409, 휴대폰 번호 메시지) |
| 4 | 이메일과 휴대폰 번호 모두 중복 | 409, 이메일 중복 메시지 | 통과 (409, 이메일 메시지) |
| 5 | 필수 입력값 누락 | 422 | 통과 (422 `missing`) |
| 6 | 잘못된 이메일 형식 입력 | 422 | 통과 (422) |
| 7 | 이름 최대 길이(20자) 초과 | 422 | 통과 (422) |
| 8 | 휴대폰 번호 최대 길이(20자) 초과 | 422 | 통과 (422) |
| 9 | 허용되지 않은 성별 입력 | 422 | 통과 (422 `enum`) |
| 10 | 허용되지 않은 부서 입력 | 422 | 통과 (422 `enum`) |
| 11 | 빈 비밀번호 입력 | 422 | 통과 (422) |
| 12 | 요청에 `"role": "ADMIN"`, `"is_active": false` 포함 | 422 (`extra_forbidden`), DB 저장 없음 | 통과 (422 `extra_forbidden`, 저장 안 됨) |
| 13 | 데이터베이스 저장 확인 | MySQL에 1건 저장 | 통과 (id 1 저장 확인) |
| 14 | 비밀번호 해싱 및 검증 | 평문과 다른 Argon2 해시값이 저장되며 verify_password 검증 성공 | 통과 (`$argon2id$`로 시작, 정답 True / 오답 False) |
| 15 | 응답 내 비밀번호 및 해시값 확인 | 미포함 | 통과 |
| 16 | 신규 사용자의 권한 확인 | PENDING | 통과 |
| 17 | 신규 사용자의 활성화 상태 확인 | true | 통과 |
| 18 | 동시 중복 생성 요청 | 한 건만 저장, 나머지 409 | 부분 확인: DB Unique 위반 시 1062와 `users.email` 키 이름 확인. 실제 동시 요청 재현은 미실시 |
| 19 | 필수 입력 필드에 null 입력 | 422 | 통과 (422) |
| 20 | 이메일 최대 길이 초과 | 422 | 통과 (422) |
| 21 | 빈 이름 입력 | 422 | 통과 (422) |
| 22 | 빈 휴대폰 번호 입력 | 422 | 통과 (422) |
| 23 | 입력값 검증 실패 시 비밀번호 노출 여부 | 응답에 `input` 및 비밀번호 미포함 | 미통과: 공통 422 처리기 미반영으로 `input`에 요청값 노출 (팀장 작업 대기) |
| 24 | 중복이 아닌 DB 저장 오류 발생 | 500, `{"detail": "서버 내부 오류가 발생했습니다."}`, rollback 수행 | 미검증: 중복이 아닌 DB 오류를 안전하게 재현하기 어려움 |
| 25 | 비밀번호 7자 입력 | 422 | 통과 (422) |
| 26 | 비밀번호 129자 입력 | 422 | 통과 (422) |
| 27 | 비밀번호에 공백만 8자 입력 | 422 | 통과 (422 `value_error`) |
| 28 | 휴대폰 번호에 영문자 포함 (`010-abcd-0000`) | 422 | 통과 (422) |
| 29 | 휴대폰 번호에 공백만 입력 | 422 | 통과 (422) |
| 30 | 하이픈 포함 휴대폰 번호 (`010-0000-0000`) | 201 | 통과 (201) |
| 31 | 요청에 `id` 또는 `created_at` 포함 | 422 (`extra_forbidden`) | 통과 (422 `extra_forbidden`) |

- 테스트 환경: 2026-12-04, 로컬 Docker MySQL 8.0, Alembic `2e8404b01b74`, 공통 코드가 반영된 `day05` 병합 후 Swagger-UI로 요청
- 13, 14, 16, 17, 18번은 Python에서 `get_user_by_email`, `verify_password`로 DB 저장값을 직접 확인했다.

## 8. 비고

- 기존 SQLAlchemy ORM 모델과 Migration을 변경하지 않는다.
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
- 휴대폰 번호의 하이픈 유무에 따른 정규화 및 중복 판단(`010-0000-0000`과 `01000000000`을 같은 번호로 볼지)은 후속 개선 사항으로 둔다.
- 실제 개인정보가 아닌 가상의 테스트 데이터를 사용한다.
- 교육용 로컬 CRUD 기준이며, 실제 의료 서비스 배포에 필요한 인증·인가와 개인정보 보호는 별도로 구현해야 한다.

## 9. 후속 확인 사항

- 23번: 공통 422 처리기가 반영되면 `input` 제외 여부를 다시 확인한다.
- 18번: 실제 동시 요청으로 중복 저장이 막히는지 추가 확인이 필요하면 진행한다.
- 24번: 아래 최종 검증에서 공통 500 응답을 모의 DB 예외로 확인했다. 실제 DB 장애 유도는 수행하지 않았다.
- `created_at`은 MySQL 컨테이너 시간대(UTC) 기준으로 저장된다. 한국 시간(KST) 기준 여부는 팀에서 결정한다.

## 최종 정책 검증

위 담당자 테스트 표는 당시 결과를 보존한다. 최종 검증에서는 실제 MySQL로 신규 회원 생성 201, Argon2id 저장, PENDING 및 활성 상태, 활성 회원 중복 409, 탈퇴 회원 이메일만·전화번호만·둘 다 재사용 시 각각 409를 확인했다. 거절된 요청으로 신규 행은 생기지 않았다. 잘못된 비밀번호 및 전화번호는 422이며 응답에 입력값이나 비밀번호가 포함되지 않았다.

자동화 테스트는 프로젝트 루트에서 다음 명령으로 실행한다. 기존 격리 테스트 15개와 정책 테스트 10개가 통과했다.

```sh
.venv/bin/python -B -m unittest discover -s tests -v
```
