# 환자 정보 수정 API

> **2026-12-11 변경 (Stage 5 ⑤, 팀장 MJY)**: 이 API는 **승인된 회원(STAFF·ADMIN) 전용**이 됐다. PENDING(승인 대기)은 403. `Authorization: Bearer <access token>`이 필요하며, 토큰 없음·만료는 401 `인증 정보가 유효하지 않습니다.`, 권한이 없으면 403 `권한이 없습니다.`. 처리·응답은 같다. Swagger에서는 Authorize 후 호출한다. 근거는 [Stage 5 설계 ⑤](../stage5_auth/05_환자_진료기록_권한_설계.md) §5.

## 1. API 개요

| 항목 | 내용 |
|---|---|
| 요구사항 ID | REQ-PTNT-004 |
| 기능명 | 환자 정보 수정 |
| HTTP Method | PATCH |
| Endpoint | `/api/v1/patients/{patient_id}` |
| Content-Type | `application/json` |
| 성공 상태 코드 | 200 OK |

## 2. 기능 설명

환자 고유 ID를 이용하여 기존 환자 정보를 수정한다.

수정 가능한 항목은 이름과 연락처이며, 두 항목 중 하나 또는 둘 다 전달하여 수정할 수 있다.

## 3. Request

### Path Parameter

| 파라미터 | 타입 | 필수 여부 | 설명 |
|---|---|---|---|
| patient_id | integer | 필수 | 수정할 환자의 고유 ID |

### Request Body 예시 1: 이름 수정

```json
{
  "name": "김수정"
}
```

### Request Body 예시 2: 연락처 수정

```json
{
  "phone_number": "01012345678"
}
```

### Request Body 예시 3: 이름과 연락처 수정

```json
{
  "name": "김수정",
  "phone_number": "01012345678"
}
```

### Request 필드

| 필드명 | 타입 | 필수 여부 | 설명 | 유효성 조건 |
|---|---|---|---|---|
| name | string | 선택 | 수정할 환자 이름 | 앞뒤 공백 제거 후 1~30자, 공백 제거 후 빈 문자열 불가 |
| phone_number | string | 선택 | 수정할 휴대폰 번호 | 숫자만 10~11자리 |

## 4. Response

### 성공: 200 OK

```json
{
  "id": 2,
  "name": "김수정",
  "age": 45,
  "gender": "M",
  "phone_number": "01012345678",
  "created_at": "2026-12-07T16:47:17",
  "updated_at": "2026-12-07T16:50:26"
}
```

| 필드명 | 타입 | 설명 |
|---|---|---|
| id | integer | 환자 고유 ID |
| name | string | 환자 이름 |
| age | integer | 환자 나이 |
| gender | string | 성별 |
| phone_number | string | 휴대폰 번호 |
| created_at | datetime | 환자 생성 일시 |
| updated_at | datetime | 환자 수정 일시 |

### 실패: 404 Not Found

존재하지 않는 환자 ID로 수정 요청한 경우 반환한다.

```json
{
  "detail": "환자를 찾을 수 없습니다."
}
```

### 실패: 422 Unprocessable Entity

수정 요청값이 유효하지 않은 경우 반환한다.

검증 대상:
- 요청 본문 전체가 `null`인 경우
- 빈 객체 `{}` 전달
- 수정 가능한 필드 값에 `null` 전달
- 수정 불가능한 필드(age, gender 등) 전달
- 이름 앞뒤 공백 제거 후 빈 문자열 또는 30자 초과
- 하이픈 포함 연락처
- 10~11자리가 아닌 연락처

## 5. 테스트 결과

| 테스트 항목 | 요청 결과 |
|---|---|
| 이름 수정 | 200 OK |
| 연락처 수정 | 200 OK |
| 이름과 연락처 동시 수정 | 200 OK (격리 검증: FakeDB 사용, 기존 DB 미접근) |
| 빈 객체 전달 | 422 Unprocessable Entity |
| 수정 불가능한 age 필드 전달 | 422 Unprocessable Entity |
| 이름 31자 입력 | 422 Unprocessable Entity |
| 하이픈 포함 연락처 | 422 Unprocessable Entity |
| 존재하지 않는 환자 ID | 404 Not Found |

## 6. 비고

- PATCH 방식으로 전달된 필드만 수정한다.
- 이름과 연락처 외의 필드는 수정할 수 없다.
- 수정 성공 시 `updated_at`이 갱신된다.
- 존재하지 않는 환자 ID에 대한 수정 요청은 404를 반환한다.
- 현재 OpenAPI 문서에는 404 응답이 별도로 선언되어 있지 않으나, 실제 API 실행에서는 404 응답을 확인했다.
- 이름과 연락처 동시 수정은 격리된 API 검증으로 확인했다. 이 검증은 MySQL이나 기존 테스트 데이터에 접근하지 않았다.
