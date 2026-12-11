# 환자 정보 상세 조회 API (REQ-PTNT-003)

> **2026-12-11 변경 (Stage 5 ⑤, 팀장 MJY)**: 이 API는 **승인된 회원(STAFF·ADMIN) 전용**이 됐다. PENDING(승인 대기)은 403. `Authorization: Bearer <access token>`이 필요하며, 토큰 없음·만료는 401 `인증 정보가 유효하지 않습니다.`, 권한이 없으면 403 `권한이 없습니다.`. 처리·응답은 같다. Swagger에서는 Authorize 후 호출한다. 근거는 [Stage 5 설계 ⑤](../stage5_auth/05_환자_진료기록_권한_설계.md) §5.

- 담당: 김지혜 `KJH` / officialkimmy92
- 브랜치: `d6-patient-read`

## 1. 기본 정보

| 항목 | 내용 |
|---|---|
| 메서드 | `GET` |
| 경로 | `/api/v1/patients/{patient_id}` |
| 설명 | 환자 한 명의 정보를 자세히 조회합니다. (화면의 `상세보기` 버튼) |
| 사용자 | 로그인된 사내 개발진, 의료 실무진, 연구진 |
| 권한 검사 | **미구현** (로그인 기능이 아직 없음) |
| 성능 | 3초 이내 응답 (NFR-PTNT-001) |

## 2. 요청

| 위치 | 이름 | 타입 | 설명 |
|---|---|---|---|
| Path | `patient_id` | integer | 조회할 환자 고유 ID |

### 요청 예시

```
GET /api/v1/patients/1
```

## 3. 성공 응답 — `200 OK`

요구사항의 확인 가능 항목(이름, 성별, 연락처, 나이)에 화면 이동용 `id`를 더했습니다.

| 필드 | 타입 | 설명 |
|---|---|---|
| `id` | integer | 환자 고유 ID |
| `name` | string | 이름 |
| `age` | integer | 나이 |
| `gender` | string \| null | 성별 (`M` / `F`) |
| `phone_number` | string | 연락처 (숫자만 10~11자리, DB 컬럼 `phone`) |

```json
{
  "id": 1,
  "name": "김환자",
  "age": 45,
  "gender": "M",
  "phone_number": "01012345678"
}
```

## 4. 오류 응답

| 상태 코드 | 언제 | 메시지 |
|---|---|---|
| `404` | 해당 ID의 환자가 없음 | `환자를 찾을 수 없습니다.` |
| `422` | `patient_id`가 숫자가 아님 | 예: `/api/v1/patients/abc` |

오류 응답 모양은 `docs/5일차_USER_API_설계.md`의 공통 형식을 따릅니다.

## 5. Swagger 확인 결과

| 확인 | 결과 |
|---|---|
| 있는 환자 상세 → 200, `id`·이름·나이·성별·연락처 | ✅ |
| 없는 환자 상세 → 404 | ✅ |
