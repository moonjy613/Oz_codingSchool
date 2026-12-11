# 환자 정보 등록 API

> **2026-12-11 변경 (Stage 5 ⑤, 팀장 MJY)**: 이 API는 **의료인 전용**이 됐다. 부서 `MEDICAL`인 STAFF와 ADMIN(부서 무관)만 호출할 수 있고, 그 외 STAFF·PENDING은 403. `Authorization: Bearer <access token>`이 필요하며, 토큰 없음·만료는 401 `인증 정보가 유효하지 않습니다.`, 권한이 없으면 403 `권한이 없습니다.`. 처리·응답은 같다. Swagger에서는 Authorize 후 호출한다. 근거는 [Stage 5 설계 ⑤](../stage5_auth/05_환자_진료기록_권한_설계.md) §5.

## 1. API 개요

| 항목 | 내용 |
|---|---|
| 요구사항 ID | REQ-PTNT-001 |
| 기능명 | 환자 정보 등록 |
| HTTP Method | POST |
| Endpoint | `/api/v1/patients` |
| Content-Type | `application/json` |
| 성공 상태 코드 | 201 Created |

## 2. 기능 설명

환자 정보를 입력받아 시스템에 신규 환자를 등록한다.

필수 입력 항목은 이름, 나이, 성별, 연락처이며, 등록이 성공하면 생성된 환자 정보를 반환한다.

## 3. Request

### Request Body

```json
{
  "name": "김환자",
  "age": 45,
  "gender": "M",
  "phone_number": "01012345678"
}
```

### Request 필드

| 필드명 | 타입 | 필수 여부 | 설명 | 유효성 조건 |
|---|---|---|---|---|
| name | string | 필수 | 환자 이름 | 앞뒤 공백 제거 후 1~30자, 공백 제거 후 빈 문자열 불가 |
| age | integer | 필수 | 환자 나이 | 0~150 |
| gender | string | 필수 | 성별 | M 또는 F |
| phone_number | string | 필수 | 휴대폰 번호 | 숫자만 10~11자리 |

## 4. Response

### 성공: 201 Created

```json
{
  "id": 2,
  "name": "김환자",
  "age": 45,
  "gender": "M",
  "phone_number": "01012345678",
  "created_at": "2026-12-07T16:47:17",
  "updated_at": null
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
| updated_at | datetime 또는 null | 환자 수정 일시 |

### 실패: 422 Unprocessable Entity

필수값 누락 또는 입력값 유효성 검증 실패 시 반환한다.

검증 대상:
- 필수 입력값 누락
- 이름 앞뒤 공백 제거 후 빈 문자열 또는 30자 초과
- 나이 범위 초과 또는 미만
- 허용되지 않은 성별 입력
- 하이픈 포함 연락처
- 10~11자리가 아닌 연락처

## 5. 테스트 결과

| 테스트 항목 | 요청 결과 |
|---|---|
| 정상 환자 등록 | 201 Created |
| 필수값 누락 | 422 Unprocessable Entity |
| 나이 -1 입력 | 422 Unprocessable Entity |
| 나이 200 입력 | 422 Unprocessable Entity |
| 성별 X 입력 | 422 Unprocessable Entity |
| 하이픈 포함 연락처 | 422 Unprocessable Entity |
| 짧은 연락처 | 422 Unprocessable Entity |
| 이름 31자 입력 | 422 Unprocessable Entity |

## 6. 비고

- 신규 환자 등록 시 환자 고유 ID가 생성된다.
- 신규 등록 시 `updated_at`은 null로 반환된다.
- 본 API는 환자 정보 등록 기능을 담당한다.
