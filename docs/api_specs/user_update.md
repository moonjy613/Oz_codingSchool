# 회원 정보 수정 API 명세서

## 1. API 개요

- API 이름: 회원 정보 수정
- 담당자: 지윤
- HTTP Method: PATCH
- Endpoint: /api/v1/users/{user_id}
- 목적: 기존 회원 정보 중 요청된 항목만 수정

## 2. Request

### Path Parameter

| Field | Type | Required |
|---|---|---|
| user_id | int | Yes |

### Request Body

| Field | Type | Required | Description |
|---|---|---|---|
| email | string | No | 이메일, 최대 255자 |
| name | string | No | 이름, 최대 20자 |
| phone_number | string | No | 전화번호, 최대 20자 |
| password | string | No | 신규 비밀번호 |
| gender | enum | No | M 또는 F |

### Request Example

```json
{
    "name": "Updated User",
    "email": "updated@example.com"
}
```

## 3. Response

- Status Code: 200 OK
- Response Schema: UserResponse
- 비밀번호 및 해싱된 비밀번호는 반환하지 않음

## 4. Error Response

| Status Code | Condition |
|---|---|
| 404 | 회원이 존재하지 않음 |
| 409 | 이메일 또는 전화번호 중복 |
| 422 | 잘못된 입력값 또는 빈 요청 |
| 500 | 예상하지 못한 서버 오류 |

## 5. Business Logic

1. 요청 데이터 유효성 검증
2. user_id를 기준으로 기존 회원 조회
3. 회원이 존재하지 않으면 404 반환
4. 실제 전달된 수정 항목 추출
5. 이메일 및 전화번호 중복 확인
6. 비밀번호 변경 시 Argon2 해싱
7. 전달된 필드만 수정
8. DB Commit
9. 수정된 회원 정보 반환
10. DB 작업 실패 시 Rollback

## 6. Test Cases

- 이름만 수정
- 여러 필드 동시 수정
- 이메일 중복
- 전화번호 중복
- 본인의 기존 이메일로 수정
- 존재하지 않는 회원 ID
- 잘못된 이메일 형식
- 허용되지 않은 gender 값
- 빈 Request Body
- 허용되지 않은 필드 입력
- 비밀번호 해싱 확인
- 수정하지 않은 기존 필드 유지 확인

### Validation Rules

- 모든 Request Body 필드는 선택 입력이다.
- 최소 하나 이상의 수정 항목을 입력해야 한다.
- 명시적인 null 입력은 허용하지 않는다.
- email은 유효한 이메일 형식이어야 한다.
- name은 1~20자이다.
- phone_number는 1~20자이다.
- password는 8~128자이다.
- gender는 M 또는 F만 허용한다.
- Schema에 정의되지 않은 필드는 허용하지 않는다.
- id, department, role, is_active, created_at,
  updated_at, hashed_password는 직접 수정할 수 없다.
- 검증 실패 시 HTTP 422를 반환한다.
