# D5 user_detail 명세서

> 본 문서는 Day05 개별 API 구현 및 검증 기록입니다. 최신 계약은 [Day05 회원 관리 API 통합 명세서](../5일차_USER_API_설계.md)를 참고해 주세요.

> **2026-12-10 변경 (Stage 5 ④, 팀장 MJY)**: 이 API는 **관리자 전용**이 됐다. `Authorization: Bearer <access token>`이 필요하며, 토큰 없음·만료는 401 `인증 정보가 유효하지 않습니다.`, 관리자가 아니면 403 `권한이 없습니다.`. 라우트에 `dependencies=[Depends(require_admin)]`만 추가했고 처리·응답은 같다. Swagger에서는 Authorize 후 호출한다. 근거는 [Stage 5 설계 ④](../stage5_auth/04_관리자_설계.md) §5-3.

# D5 개별 회원 조회 API 명세서

## 1. API 개요

| 항목 | 내용 |
|---|---|
| API 이름 | 개별 회원 조회 |
| 담당자 | 신애 |
| HTTP Method | GET |
| Endpoint | `/api/v1/users/{user_id}` |
| 성공 상태 코드 | 200 OK |
| 기능 설명 | 회원의 고유 ID를 기준으로 특정 회원의 상세 정보를 조회한다. |

## 2. 요청(Request)

### Path Parameter

| 파라미터 | 타입 | 필수 여부 | 설명 |
|---|---|---|---|
| user_id | integer | 필수 | 조회할 회원의 고유 ID |

- ORM의 Primary Key는 `Integer` 타입이다.
- Request Body는 없다.

### 요청 예시

```http
GET /api/v1/users/1
```

## 3. 응답(Response)

### 성공: 200 OK

- Response Schema: `UserResponse`
- 응답 형태: 단일 객체
- Pydantic v2의 `ConfigDict(from_attributes=True)` 적용
- 기존 ORM의 Enum 클래스인 `Gender`, `Department`, `Role`을 재사용한다.
- `hashed_password`는 응답에 포함하지 않는다.

### 응답 필드

| 필드 | 타입 | Nullable | 설명 |
|---|---|---|---|
| id | int | No | 회원 고유 ID |
| email | string | Yes | 회원 이메일 |
| name | string | Yes | 회원 이름 |
| phone_number | string | Yes | 회원 전화번호 |
| gender | Gender | No | 성별 |
| department | Department | No | 부서 |
| role | Role | No | 회원 권한 |
| is_active | bool | No | 계정 활성화 여부 |
| created_at | datetime | No | 회원 생성 일시 |
| updated_at | datetime | Yes | 회원 정보 수정 일시 |

### Enum 값

| Enum | 허용 값 |
|---|---|
| Gender | `M`, `F` |
| Department | `MEDICAL`, `DEV`, `RESEARCH` |
| Role | `PENDING`, `STAFF`, `ADMIN` |

### 성공 응답 예시

```json
{
  "id": 1,
  "email": "user@example.com",
  "name": "홍길동",
  "phone_number": "01012345678",
  "gender": "M",
  "department": "MEDICAL",
  "role": "STAFF",
  "is_active": true,
  "created_at": "2026-12-04T10:00:00",
  "updated_at": null
}
```

※ 예시는 응답 구조 설명용 데이터이며 실제 저장 데이터가 아니다.

## 4. 오류 응답

| HTTP Status | 발생 상황 | 설명 |
|---|---|---|
| 404 Not Found | 존재하지 않는 회원 ID | 해당 회원을 찾을 수 없음 |
| 422 Unprocessable Entity | 잘못된 ID 형식 | Path Parameter 검증 실패 |
| 500 Internal Server Error | 예상하지 못한 서버 오류 | 내부 오류 및 개인정보를 노출하지 않음 |

### 오류 처리 기준

- Service에서 회원이 존재하지 않는 경우 `UserNotFoundError`를 발생시킨다.
- API에서 해당 예외를 HTTP 404로 변환한다.
- 입력값 검증 오류는 FastAPI의 422 응답을 사용한다.
- 내부 DB 오류나 개인정보를 응답에 노출하지 않는다.

## 5. 처리 로직

1. 클라이언트가 `user_id`를 전달한다.
2. API에서 기존 `async_get_db` Dependency로 DB Session을 주입받는다.
3. API에서 Service의 `get_user(db, user_id)`를 호출한다.
4. Service에서 Repository의 `get_user_by_id(db, user_id)`를 호출한다.
5. Repository에서 SQLAlchemy `select`를 사용해 회원을 조회한다.
6. 조회 결과가 없으면 `UserNotFoundError`를 발생시킨다.
7. API에서 해당 예외를 HTTP 404로 변환한다.
8. 회원이 존재하면 공통 `UserResponse` 형식으로 반환한다.

## 6. 담당 파일 및 함수

| 계층 | 파일 경로 | 함수 및 역할 |
|---|---|---|
| API | `app/apis/users.py` | 개별 회원 조회 Endpoint |
| Schema | `app/schemas/users.py` | 공통 `UserResponse` 사용 |
| Repository | `app/repositories/users.py` | `get_user_by_id(db, user_id)` |
| Service | `app/services/users.py` | `get_user(db, user_id)` |

## 7. 테스트 케이스

| 테스트 ID | 테스트 상황 | 예상 결과 |
|---|---|---|
| TC-01 | 존재하는 회원 ID 전달 | 200 OK, 회원 정보 반환 |
| TC-02 | 존재하지 않는 회원 ID 전달 | 404 Not Found |
| TC-03 | 정수형이 아닌 ID 전달 | 422 Unprocessable Entity |
| TC-04 | 응답 필드 확인 | 공통 UserResponse의 10개 필드 반환 |
| TC-05 | 비밀번호 노출 여부 확인 | hashed_password 미포함 |
| TC-06 | Nullable 필드 확인 | null 값이 정상적으로 반환됨 |

## 8. 개발 시 유의사항

1. 기존 `User` ORM 모델을 그대로 사용한다.
2. 기존 `async_get_db` Dependency를 사용한다.
3. `Gender`, `Department`, `Role`은 기존 ORM Enum을 재사용한다.
4. API → Service → Repository 계층 구조를 유지한다.
5. Repository에서는 commit/rollback을 수행하지 않는다.
6. GET 조회 API이므로 commit하지 않는다.
7. 비동기 DB 호출에는 `await`를 사용한다.
8. 별도 응답 Wrapper를 만들지 않는다.
9. 공통 `UserResponse` 및 예외 클래스는 팀장 통합 버전을 사용한다.
10. 실제 DB 테스트를 완료하지 못한 경우 미검증으로 표시한다.

### 최종 정책 검증

활성 회원 상세는 200을 반환한다. 없는 회원 또는 비활성 회원은 `404 {"detail": "회원을 찾을 수 없습니다."}`를 반환한다. 실제 MySQL에서 두 경우와 잘못된 ID의 공통 422 응답, 정상 응답의 비밀번호·해시 제외를 확인했다. 이전 검증용 ID 4의 전화번호는 저장 상태 그대로 조회됐으며 데이터 수정은 수행하지 않았다.
