# 회원 목록 조회 API 명세서 (USER-LIST)

## 1. API 개요

| 항목 | 내용 |
|---|---|
| API 이름 | 회원 목록 조회 API |
| 담당자 | 신애 |
| 설명 | 등록된 전체 회원 목록을 조회한다. |
| 엔드포인트(Endpoint) | `/api/v1/users` |
| 메서드(Method) | `GET` |
| 성공 상태 코드 | 200 OK |

## 2. 요청(Request)

### Headers

별도의 필수 Header는 공통 Contract에 명시되어 있지 않다.

### Request Body

- 없음
- GET 요청이므로 요청 본문을 사용하지 않는다.

### Query Parameters

현재 공통 Contract에서 검색 및 필터링 파라미터는 확정되지 않았다.

따라서 본 명세서에서는 별도의 Query Parameter를 정의하지 않는다.

### 요청 예시

```http
GET /api/v1/users
```

## 3. 응답(Response)

### 성공: 200 OK

조회된 회원 목록을 반환한다.

- Response Schema: `list[UserResponse]`
- 응답 형태: 배열
- 별도의 응답 Wrapper를 생성하지 않는다.
- 조회 결과가 없는 경우에도 200 OK와 빈 배열을 반환한다.

### 응답 필드

| 필드명 | 타입 | Nullable | 설명 |
|---|---|---|---|
| id | integer | No | 회원 고유 ID |
| email | string | Yes | 회원 이메일 |
| name | string | Yes | 회원 이름 |
| phone_number | string | Yes | 회원 전화번호 |
| gender | Gender | No | 성별 |
| department | Department | No | 부서 |
| role | Role | No | 회원 권한 |
| is_active | boolean | No | 계정 활성화 여부 |
| created_at | datetime | No | 회원 생성 일시 |
| updated_at | datetime | Yes | 회원 정보 수정 일시 |

### Enum 기준

기존 `app.models.users`에 정의된 Enum을 재사용한다.

| Enum | 허용 값 |
|---|---|
| Gender | `M`, `F` |
| Department | `MEDICAL`, `DEV`, `RESEARCH` |
| Role | `PENDING`, `STAFF`, `ADMIN` |

### 성공 응답 예시

```json
[
  {
    "id": 1,
    "email": "hong@example.com",
    "name": "홍길동",
    "phone_number": "010-1234-5678",
    "gender": "M",
    "department": "MEDICAL",
    "role": "STAFF",
    "is_active": true,
    "created_at": "2026-12-04T10:00:00",
    "updated_at": null
  },
  {
    "id": 2,
    "email": null,
    "name": null,
    "phone_number": null,
    "gender": "F",
    "department": "DEV",
    "role": "PENDING",
    "is_active": true,
    "created_at": "2026-12-04T11:00:00",
    "updated_at": null
  }
]
```

※ 예시는 응답 구조 설명용 데이터이다.

※ `hashed_password`는 응답에 포함하지 않는다.

### 조회 결과가 없는 경우

**HTTP Status: 200 OK**

```json
[]
```

## 4. 오류 응답

| HTTP Status | 발생 상황 | 설명 |
|---|---|---|
| 500 Internal Server Error | 예상하지 못한 서버 오류 | 내부 오류 정보 및 개인정보를 노출하지 않음 |

※ 인증 및 인가 오류는 현재 공통 Contract에서 구현 기준이 확정되지 않았으므로 본 명세서의 확정 범위에서 제외한다.

## 5. 처리 로직

1. 클라이언트가 회원 목록 조회 API를 호출한다.
2. API에서 기존 `async_get_db` Dependency를 통해 DB Session을 주입받는다.
3. API에서 Service의 `get_users(db)`를 호출한다.
4. Service에서 Repository의 `get_users(db)`를 호출한다.
5. Repository에서 SQLAlchemy `select`를 이용해 회원 목록을 조회한다.
6. 조회 결과를 반환한다.
7. API에서 `list[UserResponse]` 형식으로 응답한다.
8. 조회 결과가 없으면 빈 배열을 반환한다.

## 6. 담당 파일 및 함수

| 계층 | 파일 경로 | 함수 및 역할 |
|---|---|---|
| API | `app/apis/users.py` | 회원 목록 조회 Endpoint |
| Schema | `app/schemas/users.py` | 공통 `UserResponse` 사용 |
| Repository | `app/repositories/users.py` | `get_users(db)` |
| Service | `app/services/users.py` | `get_users(db)` |

### 계층별 책임

- API: Router, Depends, response_model 및 HTTP 예외 변환
- Schema: 응답 데이터 검증
- Repository: SQLAlchemy를 이용한 회원 목록 조회
- Service: 조회 업무 로직 처리

## 7. 테스트 케이스

| 테스트 ID | 테스트 상황 | 예상 결과 |
|---|---|---|
| TC-01 | 회원 데이터가 존재하는 경우 | 200 OK, 회원 목록 반환 |
| TC-02 | 회원 데이터가 없는 경우 | 200 OK, 빈 배열 반환 |
| TC-03 | 여러 회원 데이터가 존재하는 경우 | 200 OK, 전체 회원 목록 반환 |
| TC-04 | 응답 필드 확인 | 공통 UserResponse의 10개 필드 반환 |
| TC-05 | 비밀번호 노출 여부 확인 | hashed_password 미포함 |
| TC-06 | Nullable 필드 확인 | null 값이 정상적으로 반환됨 |

## 8. 개발 시 유의사항

1. 기존 `User` ORM 모델을 그대로 사용한다.
2. 기존 `async_get_db` Dependency를 사용한다.
3. `Gender`, `Department`, `Role`은 기존 ORM Enum을 재사용한다.
4. API → Service → Repository 계층 구조를 유지한다.
5. 동일한 DB Session을 각 계층에 전달한다.
6. Repository에서는 commit/rollback을 수행하지 않는다.
7. GET 조회 API이므로 commit하지 않는다.
8. 비동기 DB 호출에는 `await`를 사용한다.
9. 응답은 `list[UserResponse]`로 반환하고 별도의 Wrapper를 만들지 않는다.
10. 비밀번호 및 비밀번호 해시는 응답에 포함하지 않는다.
11. 실제 DB 테스트를 완료하지 못한 경우 미검증으로 표시한다.