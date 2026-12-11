# 환자 목록 조회 API (REQ-PTNT-002)

> **2026-12-11 변경 (Stage 5 ⑤, 팀장 MJY)**: 이 API는 **승인된 회원(STAFF·ADMIN) 전용**이 됐다. PENDING(승인 대기)은 403. `Authorization: Bearer <access token>`이 필요하며, 토큰 없음·만료는 401 `인증 정보가 유효하지 않습니다.`, 권한이 없으면 403 `권한이 없습니다.`. 처리·응답은 같다. Swagger에서는 Authorize 후 호출한다. 근거는 [Stage 5 설계 ⑤](../stage5_auth/05_환자_진료기록_권한_설계.md) §5.

- 담당: 김지혜 `KJH` / officialkimmy92
- 브랜치: `d6-patient-read`

## 1. 기본 정보

| 항목 | 내용 |
|---|---|
| 메서드 | `GET` |
| 경로 | `/api/v1/patients` |
| 설명 | 등록된 환자 정보를 목록으로 조회합니다. 이름 검색, 성별·나이 범위 필터를 쓸 수 있습니다. |
| 사용자 | 로그인된 사내 개발진, 의료 실무진, 연구진 |
| 권한 검사 | **미구현** (로그인 기능이 아직 없음) |
| 정렬 | 최근 등록 순 (`id` 내림차순) |
| 페이지네이션 | 없음 (요구사항에 없음) |
| 성능 | 3초 이내 응답 (NFR-PTNT-001) |

## 2. 요청 (Query 파라미터, 모두 선택)

| 이름 | 타입 | 규칙 | 설명 |
|---|---|---|---|
| `name` | string | 없음 | 이름에 이 글자가 **들어 있으면** 검색됨 (부분 일치) |
| `gender` | string | `M` 또는 `F` | 성별 필터 |
| `min_age` | integer | 0~150 | 이 나이 **이상** (경계 포함) |
| `max_age` | integer | 0~150 | 이 나이 **이하** (경계 포함) |

- 아무것도 안 보내면 전체 목록을 돌려줍니다.
- 여러 개를 같이 보내면 **모두 만족하는** 환자만 돌려줍니다 (AND 조건).
- `min_age`가 `max_age`보다 크면 422입니다.

### 요청 예시

```
GET /api/v1/patients
GET /api/v1/patients?name=김
GET /api/v1/patients?gender=F
GET /api/v1/patients?min_age=30&max_age=60
```

## 3. 성공 응답 — `200 OK`

| 필드 | 타입 | 설명 |
|---|---|---|
| `id` | integer | 환자 고유 ID |
| `name` | string | 이름 |
| `age` | integer | 나이 |
| `gender` | string \| null | 성별 (`M` / `F`) |
| `phone_number` | string | 연락처 (숫자만 10~11자리, DB 컬럼 `phone`) |
| `created_at` | datetime | 생성일시 |
| `updated_at` | datetime \| null | 수정일시 |

```json
[
  {
    "id": 3,
    "name": "김서연",
    "age": 52,
    "gender": "F",
    "phone_number": "01022223333",
    "created_at": "2026-12-07T15:10:00",
    "updated_at": null
  },
  {
    "id": 1,
    "name": "김환자",
    "age": 45,
    "gender": "M",
    "phone_number": "01012345678",
    "created_at": "2026-12-07T15:00:00",
    "updated_at": null
  }
]
```

조건에 맞는 환자가 없으면 빈 목록 `[]`과 함께 200을 돌려줍니다.

## 4. 오류 응답

| 상태 코드 | 언제 | 예시 |
|---|---|---|
| `422` | `gender`가 `M`/`F`가 아님 | `?gender=X` |
| `422` | 나이가 숫자가 아니거나 0~150 밖 | `?min_age=abc`, `?max_age=200` |
| `422` | `min_age`가 `max_age`보다 큼 | `?min_age=60&max_age=30` |

오류 응답 모양은 `docs/5일차_USER_API_설계.md`의 공통 형식을 따릅니다.

## 5. Swagger 확인 결과

| 확인 | 결과 |
|---|---|
| 필터 없이 → 200, 최근 등록 순 | ✅ |
| `name=김` → 이름에 "김"이 들어간 환자만 | ✅ |
| `gender=F` → 여성만 | ✅ |
| `min_age=30&max_age=60` → 그 사이만 | ✅ |
| `min_age=60&max_age=30` → 422 | ✅ |
