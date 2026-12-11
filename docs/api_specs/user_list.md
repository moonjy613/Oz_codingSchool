# 회원 목록 조회 API 명세서 (USER-LIST)

> 본 문서는 Day05 개별 API 구현 및 검증 기록입니다. 최신 계약은 [Day05 회원 관리 API 통합 명세서](../5일차_USER_API_설계.md)를 참고해 주세요.

> **2026-12-10 변경 (Stage 5 ④, 팀장 MJY)**: 결과를 `id` 오름차순으로 정렬한다(관리자 목록과 같은 Repository 함수). 인증 없이 공개로 유지한다(프론트 임시 로그인이 사용, ⑥에서 처리). 관리자 화면은 [관리자 회원 목록 API](admin_user_list.md)를 쓴다.

> **2026-12-11 변경 (Stage 5 ⑥, 팀장 MJY)**: 프론트 임시 로그인(`setTempUser`)을 제거하면서 이 API는 **관리자 전용**이 됐다. `Authorization: Bearer <access token>`이 필요하며, 토큰 없음·만료는 401 `인증 정보가 유효하지 않습니다.`, 관리자가 아니면 403 `권한이 없습니다.`. 라우트에 `dependencies=ADMIN_ONLY`만 추가했고 처리·응답·정렬은 같다. 화면의 회원 관리는 계속 [관리자 회원 목록 API](admin_user_list.md)를 쓴다.

## 1. API 개요

| 항목 | 내용 |
|---|---|
| API명 | 회원 목록 조회 |
| Method | GET |
| Endpoint | `/api/v1/users` |
| 담당자 | 신애 |
| 목적 | 전체 회원 목록을 조회하고 이름·이메일 및 부서 조건으로 필터링한다. |
| 인증 | 이번 과제의 공통 인증·인가 구현 범위 확인 후 적용 예정 |
| Response Schema | 공통 `UserResponse` |

## 2. 요청 정보

### 2-1. Endpoint

```http
GET /api/v1/users
```

기존 공통 Router를 사용하며 별도의 `/admin` 경로를 추가하지 않는다.

### 2-2. Query Parameters

| 파라미터 | 타입 | 필수 여부 | 설명 |
|---|---|---|---|
| keyword | string | 선택 | 이름 또는 이메일 검색 |
| department | Department Enum | 선택 | 부서별 필터링 |

**검색 및 필터 예시**

이름 또는 이메일 검색:

```http
GET /api/v1/users?keyword=kim
```

부서별 조회:

```http
GET /api/v1/users?department=MEDICAL
```

검색과 부서 필터 동시 적용:

```http
GET /api/v1/users?keyword=kim&department=MEDICAL
```

### 2-3. Department Enum

기존 ORM에 정의된 `Department` Enum을 재사용한다.

| 값 | 설명 |
|---|---|
| `MEDICAL` | 의료 부서 |
| `DEV` | 개발 부서 |
| `RESEARCH` | 연구 부서 |

별도의 Enum 클래스를 새로 정의하지 않는다.

## 3. Response

### 3-1. 성공 응답

- Status Code: `200 OK`
- Response Type: `list[UserResponse]`
- 별도의 `users` 응답 Wrapper를 사용하지 않는다.
- 조회 결과가 없는 경우에도 `200 OK`와 빈 배열 `[]`을 반환한다.

### 3-2. 공통 UserResponse

개별 회원 조회 및 PATCH API와 동일한 공통 `UserResponse`를 사용한다.

| 필드 | 타입 | Nullable | 설명 |
|---|---|---|---|
| id | integer | No | 회원 고유 ID |
| email | string | Yes | 이메일 |
| name | string | Yes | 회원 이름 |
| phone_number | string | Yes | 휴대전화 번호 |
| gender | Gender Enum | No | 성별 |
| department | Department Enum | No | 부서 |
| role | Role Enum | No | 회원 권한 |
| is_active | boolean | No | 활성 상태 |
| created_at | datetime | No | 생성 일시 |
| updated_at | datetime | Yes | 수정 일시 |

- 기존 ORM의 `Gender`, `Department`, `Role` Enum을 재사용한다.
- `hashed_password` 및 비밀번호 관련 정보는 응답에 포함하지 않는다.
- Nullable 여부는 기존 User ORM 정의를 따른다.

### 3-3. 응답 예시

```json
[
  {
    "id": 1,
    "email": "user@example.com",
    "name": "김신애",
    "phone_number": "010-1234-5678",
    "gender": "F",
    "department": "MEDICAL",
    "role": "STAFF",
    "is_active": true,
    "created_at": "2026-12-04T10:00:00",
    "updated_at": null
  }
]
```

### 3-4. 조회 결과가 없는 경우

```json
[]
```

Status Code: `200 OK`

## 4. 오류 응답

| HTTP Status | 상황 | 처리 |
|---|---|---|
| 422 Unprocessable Entity | Query Parameter의 형식 또는 Enum 값이 유효하지 않은 경우 | FastAPI/Pydantic 검증 오류 |
| 500 Internal Server Error | 예상하지 못한 서버 내부 오류 | 내부 오류 상세 정보는 외부에 노출하지 않음 |

인증 및 권한 오류(401, 403)는 이번 과제의 공통 인증·인가 적용 범위가 확정되면 반영한다.

## 5. 계층별 처리 로직

### 5-1. API Layer

파일: `app/apis/users.py`

- 기존 `router` 사용
- `GET /api/v1/users` 경로 등록
- Query Parameter `keyword`, `department` 수신
- `async_get_db`를 통한 DB 세션 주입
- Service 계층에 조회 요청 전달
- `response_model=list[UserResponse]` 지정

### 5-2. Service Layer

파일: `app/services/users.py`

- Repository의 회원 목록 조회 함수 호출
- 검색어 및 부서 필터 조건 전달
- 조회 결과 반환
- GET 요청이므로 commit/rollback을 수행하지 않는다.

### 5-3. Repository Layer

파일: `app/repositories/users.py`

- SQLAlchemy `select()`를 사용하여 회원 데이터 조회
- `keyword`가 전달되면 이름 또는 이메일 검색 조건 적용
- `department`가 전달되면 부서 조건 적용
- 조회 결과를 ORM User 객체 목록으로 반환
- Repository에서 commit/rollback을 수행하지 않는다.

## 6. 테스트 케이스

| No. | 테스트 항목 | 요청 조건 | 기대 결과 |
|---|---|---|---|
| 1 | 전체 회원 조회 | 조건 없이 요청 | 200, 회원 목록 반환 |
| 2 | 회원이 없는 경우 | DB에 회원 데이터 없음 | 200, `[]` 반환 |
| 3 | 이름 검색 | `keyword=kim` | 이름 검색 조건에 맞는 회원 반환 |
| 4 | 이메일 검색 | `keyword=user` | 이메일 검색 조건에 맞는 회원 반환 |
| 5 | 부서별 조회 | `department=MEDICAL` | 해당 부서 회원 반환 |
| 6 | 검색 및 필터 동시 적용 | keyword + department | 두 조건을 적용한 회원 반환 |
| 7 | 잘못된 Enum 값 | `department=UNKNOWN` | 422 반환 |
| 8 | 잘못된 Query Parameter | 유효하지 않은 요청 형식 | 422 반환 |

실제 DB 테스트를 완료하지 못한 경우 미검증으로 표시한다.

## 7. 보안 및 공통 개발 기준

- 기존 공통 Router와 DB Session Dependency를 사용한다.
- 공통 `UserResponse`를 재사용한다.
- 기존 ORM의 Enum을 재사용한다.
- 비밀번호 및 해시값을 응답에 포함하지 않는다.
- 인증 및 ADMIN 권한 검증은 팀 공통 구현 범위에 따라 추후 연동한다.
- 다른 담당자가 구현한 공통 Schema 및 Service 코드를 중복 작성하지 않는다.

## 8. 구현 범위 및 유의 사항

- 목록 조회는 `200 OK`를 기본 성공 응답으로 사용한다.
- 조회 결과가 없더라도 404를 반환하지 않는다.
- 별도의 응답 Wrapper를 사용하지 않는다.
- 페이지네이션 및 정렬 기능은 이번 명세 범위에 포함하지 않는다.
- 공통 `UserResponse`와 계층별 함수는 최종 Merge 단계에서 통합한다.

### 최종 정책 검증

실제 MySQL에서 활성 회원만 반환되는지, 이름과 이메일 검색, 부서 필터, 조합 필터, 결과가 없는 경우의 빈 배열을 확인했다. 잘못된 부서는 공통 422 응답으로 처리됐으며, 오류 항목은 `type`, `loc`, `msg`만 포함했다. 비밀번호 및 해시 필드는 목록에 포함되지 않았다.
