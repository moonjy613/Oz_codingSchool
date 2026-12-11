# 진료기록 상세 조회 API 명세

> **2026-12-11 변경 (Stage 5 ⑤, 팀장 MJY)**: 이 API는 **승인된 회원(STAFF·ADMIN) 전용**이 됐다. PENDING(승인 대기)은 403. `Authorization: Bearer <access token>`이 필요하며, 토큰 없음·만료는 401 `인증 정보가 유효하지 않습니다.`, 권한이 없으면 403 `권한이 없습니다.`. 처리·응답은 같다. Swagger에서는 Authorize 후 호출한다. 근거는 [Stage 5 설계 ⑤](../stage5_auth/05_환자_진료기록_권한_설계.md) §5.

| 항목 | 내용 |
| --- | --- |
| 요구사항 | REQ-MDR-003 진료기록 상세 조회 |
| 담당 | 권지수 (`KJS`, wltnkwon) |
| 브랜치 | `d6-record-read` → `day06` |
| 구현 파일 | `app/apis/medical_records.py`, `app/services/medical_records.py`, `app/repositories/medical_records.py` |

## 1. 요약

| Method | Endpoint | 정상 응답 | 주요 오류 |
| --- | --- | --- | --- |
| GET | `/api/v1/medical-records/{record_id}` | 200 | 404, 422, 500 |

진료기록 목록에서 상세보기 버튼을 누르면 진료기록 한 건의 전체 증상과 흉부 X-Ray 이미지 주소를 보여 준다.

## 2. 요청

| 위치 | 이름 | 타입 | 필수 | 설명 |
| --- | --- | --- | --- | --- |
| Path | `record_id` | integer | 필수 | 진료 기록 ID |

Query 매개변수와 요청 본문은 없다.

```http
GET /api/v1/medical-records/12
```

## 3. 처리 순서

1. `record_id`가 정수가 아니면 FastAPI가 `422`를 반환한다.
2. 진료기록이 없으면 `404 진료기록을 찾을 수 없습니다.`
3. `xray_images`에서 `record_id`가 같은 행의 `image_url`을 읽어 `xray_image_url`로 반환한다. 이미지 행이 없으면 `null`이다.
4. 증상은 생략하지 않고 전체를 반환한다.

## 4. 정상 응답

`200 OK`.

| 필드 | 타입 | 설명 |
| --- | --- | --- |
| `id` | integer | 진료 기록 ID |
| `patient_id` | integer | 환자 고유 ID. 요구사항 항목 외 추가(환자 상세로 돌아가기용, 팀 결정) |
| `chart_number` | string | 진료 차트 넘버 |
| `symptoms` | string | 증상 전체 |
| `xray_image_url` | string 또는 null | 흉부 X-Ray 이미지 주소. 예: `/media/xray-images/3f2a...c1.png` |
| `created_at` | datetime 문자열 | 생성일시 |

```json
{
  "id": 12,
  "patient_id": 1,
  "chart_number": "C-2026-0002",
  "symptoms": "3일 전부터 38도 이상의 발열과 마른기침이 지속되며, 밤에 기침이 심해져 수면이 어렵다고 함. 흉통과 호흡 시 불편감을 호소하고, 가래는 소량이며 색은 투명함. 최근 1주일 내 해외 여행력은 없고, 가족 중 비슷한 증상을 보이는 사람이 있다고 함.",
  "xray_image_url": "/media/xray-images/3f2a9b7c1d4e4f6a8b0c2d4e6f8a1c3e.png",
  "created_at": "2026-12-07T15:10:00"
}
```

### 이미지 보기

`xray_image_url`은 서버 기준 주소다. `main.py`가 `/media`를 정적 파일로 열어 두었으므로, 서버 주소 뒤에 붙여 브라우저에서 열면 이미지가 보인다.

```text
http://127.0.0.1:8000/media/xray-images/3f2a9b7c1d4e4f6a8b0c2d4e6f8a1c3e.png
```

## 5. 오류 응답

| HTTP 상태 | 조건 | 응답 본문 |
| --- | --- | --- |
| 404 | 진료기록이 없음 | `{"detail": "진료기록을 찾을 수 없습니다."}` |
| 422 | `record_id`가 정수가 아님(예: `abc`) | Day05 공통 형식: `type`, `loc`, `msg`를 담은 오류 배열, `loc`는 `["path", "record_id"]` |
| 500 | 예상하지 못한 서버·DB 오류 | `{"detail": "서버 내부 오류가 발생했습니다."}` |

## 6. Swagger 확인

확인일: 2026-12-07, 로컬 서버(`d6-record-read` 브랜치)

| # | 입력 | 기대 결과 | 결과 |
| --- | --- | --- | --- |
| D1 | 이미지와 함께 등록한 진료기록 ID | `200`, 6개 필드, `xray_image_url`이 `/media/xray-images/`로 시작 | 미실시 (등록 API 병합 후 확인) |
| D2 | 증상 101자로 등록한 진료기록 ID | `symptoms`가 101자 전체(생략 없음) | 미실시 (등록 API 병합 후 확인) |
| D3 | D1의 `xray_image_url`을 `http://127.0.0.1:8000` 뒤에 붙여 브라우저에서 열기 | 이미지가 보임 | 미실시 (등록 API 병합 후 확인) |
| D4 | 없는 `record_id` (예: `99999`) | `404`, `진료기록을 찾을 수 없습니다.` | 통과 |
| D5 | `record_id`에 `abc` | `422` | 통과 |

D1~D3은 테스트 데이터가 필요하다. 진료기록 등록(MJY)이 아직 `day06`에 병합되지 않아 데이터를 만들 수 없었다. 병합 후 확인해 결과를 갱신한다.

## 7. 미구현·차이

- 로그인·권한 검사 미구현: 요구사항의 "로그인된 개발진·의료 실무진·연구진" 조건은 로그인 구현 후 적용한다.
- 응답에 `patient_id`를 추가했다(REQ-MDR-003 필드 외, 팀 결정).
- 이미지는 `/media` 정적 경로로 제공하므로 이미지 주소 자체에는 권한 검사가 없다. 로그인 구현 시 함께 검토한다.
- 응답 시간(NFR-MDR-001, 3초 이내): 미검증. Swagger 실행 결과로 측정하면 이 칸을 갱신한다.