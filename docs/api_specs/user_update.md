# 회원 정보 수정 API 명세서

> 본 문서는 Day05 개별 API 구현 및 검증 기록입니다. 최신 계약은 [Day05 회원 관리 API 통합 명세서](../5일차_USER_API_설계.md)를 참고해 주세요.

> **2026-12-10 변경 (Stage 5 ④, 팀장 MJY)**: 이 API는 **관리자 전용**이 됐다. `Authorization: Bearer <access token>`이 필요하며, 토큰 없음·만료는 401 `인증 정보가 유효하지 않습니다.`, 관리자가 아니면 403 `권한이 없습니다.`. 라우트에 `dependencies=[Depends(require_admin)]`만 추가했고 처리·응답은 같다. Swagger에서는 Authorize 후 호출한다. 근거는 [Stage 5 설계 ④](../stage5_auth/04_관리자_설계.md) §5-3.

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
| phone_number | string | No | 숫자와 하이픈만 허용, 최대 20자 |
| password | string | No | 8~128자, 공백만 입력 불가 |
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
| 404 | 회원이 존재하지 않거나 비활성 상태. `회원을 찾을 수 없습니다.` |
| 409 | 이메일 또는 휴대폰 번호 중복. `이미 사용 중인 이메일입니다.` 또는 `이미 사용 중인 휴대폰 번호입니다.` |
| 422 | 잘못된 입력값 또는 빈 요청 |
| 500 | 예상하지 못한 서버 오류 |

## 5. Business Logic

1. 요청 데이터 유효성 검증
2. user_id를 기준으로 기존 회원 조회
3. 회원이 존재하지 않거나 비활성 상태이면 변경 없이 404 반환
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
- phone_number는 POST와 같은 규칙을 사용한다. 숫자와 하이픈만 허용하고 빈 문자열·영문자·공백을 거부하며 최대 20자이다.
- password는 POST와 같은 규칙을 사용한다. 8~128자이며 공백만 입력할 수 없다.
- 생략한 필드는 기존 값을 유지한다. 기존 저장값에 대해 소급 검증을 적용하지 않는다.
- gender는 M 또는 F만 허용한다.
- Schema에 정의되지 않은 필드는 허용하지 않는다.
- id, department, role, is_active, created_at,
  updated_at, hashed_password는 직접 수정할 수 없다.
- 검증 실패 시 HTTP 422를 반환한다.

### 공통 오류 응답

404와 409는 `{"detail": "오류 메시지"}`를 반환한다. DB 중복 제약 위반(1062)의 공통 문구는 `이미 사용 중인 회원 정보입니다.`이다. 422는 `detail` 배열의 각 항목에 `type`, `loc`, `msg`만 담는다. 예상하지 못한 오류는 500과 `{"detail": "서버 내부 오류가 발생했습니다."}`를 반환한다.

### 최종 정책 검증

실제 MySQL에서 정상 수정 200, 생략 필드 유지, `updated_at` 갱신, 새 비밀번호 Argon2id 검증, 공백 비밀번호·잘못된 전화번호·명시적 null의 422, 중복 409, 미존재·비활성 회원 404와 거부 후 행 불변을 확인했다. 레거시 전화번호·해시가 있는 회원의 이름만 수정하는 경우는 격리 테스트로 검증했다. 자동화 테스트는 `.venv/bin/python -B -m unittest discover -s tests -v`로 실행한다.
