# D5 user_detail 명세서

## 1. API 개요

| 항목 | 내용 |
|---|---|
| API 이름 | 개별 회원 조회 |
| 담당자 | 신애 |
| HTTP Method | GET |
| Endpoint | `/api/v1/users/{user_id}` |
| 성공 상태 코드 | 200 OK |
| 기능 설명 | 회원의 고유 ID를 기준으로 특정 회원의 정보를 조회한다. |

## 2. 요청(Request)

### Path Parameter

| 파라미터 | 타입 | 필수 여부 | 설명 |
|---|---|---|---|
| user_id | integer | 필수 | 조회할 회원의 고유 ID |

- 실제 ORM의 Primary Key는 `Integer` 타입이다.
- Request Body는 없다.
- `user_id`는 경로를 통해 전달한다.

### 요청 예시

```http
GET /api/v1/users/1
```

## 3. 응답(Response)

### 3-1. 성공 응답

**HTTP Status: 200 OK**

조회한 회원의 정보를 반환한다.

- Response Schema: `UserResponse`
- 응답 형태: 단일 객체
- Pydantic v2의 `ConfigDict(from_attributes=True)` 적용
- 비밀번호 및 비밀번호 해시는 응답에서 제외한다.

| 필드 | ORM 타입 | Nullable | 설명 |
|---|---|---|---|
| id | int | No | 회원 고유 ID |
| name | str | Yes | 회원 이름 |
| email | str | Yes | 회원 이메일 |

### 성공 응답 예시

```json
{
  "id": 1,
  "name": "홍길동",
  "email": "user@example.com"
}
```

※ 위 예시는 응답 구조를 설명하기 위한 예시 데이터이다. 최종 Schema는 팀장이 통합하는 `UserResponse`를 사용한다.

## 4. 오류 응답

| HTTP Status | 예외 및 발생 상황 | 설명 |
|---|---|---|
| 404 Not Found | `UserNotFoundError` | 해당 회원 ID의 데이터가 존재하지 않는 경우 |
| 422 Unprocessable Entity | Path Parameter 검증 실패 | 정수형이 아닌 ID가 전달된 경우 |
| 500 Internal Server Error | 예상하지 못한 서버 오류 | 내부 오류 정보 및 개인정보를 노출하지 않는다. |

### 오류 처리 기준

- Service에서 회원이 존재하지 않는 경우 `UserNotFoundError`를 발생시킨다.
- API에서 해당 예외를 HTTP 404로 변환한다.
- 입력값 검증 오류는 FastAPI의 422 응답을 사용한다.
- 내부 DB 오류나 개인정보를 응답에 노출하지 않는다.

## 5. 처리 로직

1. 클라이언트가 `user_id`를 전달한다.
2. API에서 `async_get_db`를 통해 DB Session을 주입받는다.
3. API에서 Service의 `get_user(db, user_id)`를 호출한다.
4. Service에서 Repository의 `get_user_by_id(db, user_id)`를 호출한다.
5. Repository에서 SQLAlchemy `select`를 사용하여 회원을 조회한다.
6. 조회 결과가 없는 경우 `UserNotFoundError`를 발생시킨다.
7. API에서 해당 예외를 HTTP 404로 변환한다.
8. 회원이 존재하면 `UserResponse` 형식으로 반환한다.

## 6. 담당 파일 및 함수

| 계층 | 파일 경로 | 함수 및 역할 |
|---|---|---|
| API | `app/apis/users.py` | 개별 회원 조회 Endpoint 구현 |
| Schema | `app/schemas/users.py` | 공통 `UserResponse` 사용 |
| Repository | `app/repositories/users.py` | `get_user_by_id(db, user_id)` |
| Service | `app/services/users.py` | `get_user(db, user_id)` |

### 계층별 책임

- API: Router, Depends, response_model 및 HTTP 예외 변환
- Schema: 응답 데이터 검증
- Repository: SQLAlchemy를 이용한 회원 조회
- Service: 회원 존재 여부 확인 및 업무 로직 처리

## 7. 테스트 케이스

| 테스트 ID | 테스트 상황 | 예상 결과 |
|---|---|---|
| TC-01 | 존재하는 회원 ID 전달 | 200 OK, 해당 회원 정보 반환 |
| TC-02 | 존재하지 않는 회원 ID 전달 | 404 Not Found |
| TC-03 | 정수형이 아닌 ID 전달 | 422 Unprocessable Entity |
| TC-04 | 응답 데이터 확인 | 비밀번호 및 해시값 미포함 |

## 8. 개발 시 유의사항

1. 기존 `User` ORM 모델을 그대로 사용하며 임의로 모델이나 Migration을 변경하지 않는다.
2. 기존 `async_get_db` Dependency를 사용한다.
3. API → Service → Repository 계층 구조를 유지한다.
4. 동일한 DB Session을 각 계층에 전달한다.
5. Repository에서는 commit/rollback을 수행하지 않는다.
6. GET 조회 API이므로 commit하지 않는다.
7. 비동기 DB 호출에는 `await`를 사용한다.
8. 별도의 응답 Wrapper를 생성하지 않는다.
9. 팀 공통 `UserResponse` 및 예외 클래스를 사용한다.
10. 실제 DB 테스트를 완료하지 못한 경우 미검증으로 표시한다.