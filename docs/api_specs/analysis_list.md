# 예측 결과 목록 API 명세

> **2026-12-11 변경 (Stage 5 ⑤, 팀장 MJY)**: 이 API는 **승인된 회원(STAFF·ADMIN) 전용**이 됐다. PENDING(승인 대기)은 403. `Authorization: Bearer <access token>`이 필요하며, 토큰 없음·만료는 401 `인증 정보가 유효하지 않습니다.`, 권한이 없으면 403 `권한이 없습니다.`. 처리·응답은 같다. Swagger에서는 Authorize 후 호출한다. 근거는 [Stage 5 설계 ⑤](../stage5_auth/05_환자_진료기록_권한_설계.md) §5.

| 항목 | 내용 |
| --- | --- |
| 요구사항 | REQ-PRED-002 예측 결과 목록 |
| 담당 | 권지수 (`KJS`, wltnkwon) |
| 브랜치 | `d7-analyses` → `day07` |
| 구현 파일 | `app/apis/medical_records.py`, `app/services/ai_analysis_results.py`, `app/repositories/ai_analysis_results.py` |

## 1. 요약

| Method | Endpoint | 정상 응답 | 주요 오류 |
| --- | --- | --- | --- |
| GET | `/api/v1/medical-records/{record_id}/analyses` | 200 | 404, 422, 500 |

진료기록 상세 페이지의 AI 예측 결과 섹션에서 한 진료기록의 폐렴 예측 결과를 최신순 목록으로 보여 준다.
DB만 조회하며 AI 추론은 하지 않는다. 프론트 `static/apis.js`의 `getMedicalRecordAnalyses`가 이 주소를 호출한다.

## 2. 요청

| 위치 | 이름 | 타입 | 필수 | 설명 |
| --- | --- | --- | --- | --- |
| Path | `record_id` | integer | 필수 | 진료기록 고유 ID |

Query 매개변수와 요청 본문은 없다.

```http
GET /api/v1/medical-records/3/analyses
```

## 3. 처리 순서

1. `record_id`가 정수가 아니면 FastAPI가 `422`를 반환한다.
2. 진료기록이 없으면 `404 진료기록을 찾을 수 없습니다.`
3. 해당 진료기록의 예측 결과를 `created_at` 내림차순, 같으면 `id` 내림차순(최신순)으로 조회한다.
4. 각 결과를 `AIAnalysisResponse`로 변환한다. DB `confidence`(`Numeric(5,2)`, 예: `94.80`)는 숫자(`94.8`)로, DB의 빈 문자열 `heatmap_url`은 `null`로 바뀐다.
5. 예측 결과가 없으면 `200`과 빈 배열 `[]`을 반환한다.

진료기록이 있는지 먼저 확인하는 이유: 확인하지 않으면 없는 진료기록도 결과가 0개인 것처럼 `[]`가 나와서, "예측을 아직 안 한 기록"과 "존재하지 않는 기록"을 구분할 수 없다.

## 4. 정상 응답

`200 OK`, 예측 결과 배열.

| 필드 | 타입 | 요구사항 항목 | 설명 |
| --- | --- | --- | --- |
| `id` | integer | 고유 ID | 예측 결과 ID (`ai_analysis_results.id`) |
| `record_id` | integer | - | 진료기록 ID |
| `is_pneumonia` | boolean | 폐렴 여부 | `true` = 폐렴, `false` = 정상 |
| `confidence` | number | Confidence | 예측한 클래스의 softmax 확률 × 100 (0~100, 소수 둘째 자리) |
| `heatmap_url` | string \| null | Hitmap Image URL | 히트맵 미구현이라 항상 `null` |
| `ai_model` | string | 사용한 모델 | 예: `SimpleCNN-baseline-v1` |
| `created_at` | datetime 문자열 | 예측 수행 일시 | 결과 저장 시각 |

```json
[
  {
    "id": 1,
    "record_id": 3,
    "is_pneumonia": true,
    "confidence": 94.8,
    "heatmap_url": null,
    "ai_model": "SimpleCNN-baseline-v1",
    "created_at": "2026-12-08T16:10:00"
  }
]
```

예측 결과가 없는 진료기록:

```json
[]
```

같은 진료기록을 같은 모델로 다시 예측 요청하면 예측 실행 API가 저장된 결과를 재사용한다.
모델(`ai_model`)이 바뀌면 모델별로 결과가 쌓여 여러 개가 된다.

## 5. 오류 응답

| HTTP 상태 | 조건 | 응답 본문 |
| --- | --- | --- |
| 404 | 진료기록이 없음 | `{"detail": "진료기록을 찾을 수 없습니다."}` |
| 422 | `record_id`가 정수가 아님(예: `abc`) | Day05 공통 형식: `type`, `loc`, `msg`를 담은 오류 배열, `loc`는 `["path", "<redacted>"]` |
| 500 | 예상하지 못한 서버·DB 오류 | `{"detail": "서버 내부 오류가 발생했습니다."}` |

## 6. Swagger 확인

확인일: 2026-12-08, 로컬 서버(`d7-analyses` 브랜치)

| # | 입력 | 기대 결과 | 결과 | 응답 시간 |
| --- | --- | --- | --- | --- |
| A1 | 예측하기 전 진료기록의 `record_id` | `200`, `[]` | 통과 | 8ms |
| A2 | 없는 `record_id` (`999999`) | `404`, `진료기록을 찾을 수 없습니다.` | 통과 | 7ms |
| A3 | `record_id`에 `abc` | `422`, `loc`가 `["path", "<redacted>"]` | 통과 | 5ms |
| A4 | 예측 실행 후 같은 `record_id` (`6`) | `200`, 1개, `heatmap_url`이 `null`, `ai_model`이 `SimpleCNN-baseline-v1` | 통과 (day07 병합 상태, curl, 팀장 확인) | 26ms |
| A5 | 같은 기록을 한 번 더 예측 실행한 뒤 조회 | 여전히 1개, `id`·`created_at` 변화 없음 | 통과 (record 6 예측 2회 후 `id` `1`, `created_at` `2026-12-08T08:36:06` 그대로) | 26ms |
| A6 | FN 예시(`train_1597.png`) 진료기록 예측 후 조회 | `is_pneumonia`가 `false` (실제는 폐렴) | 시간 관계상 API로는 미실시 (함수 단위로 `(False, 79.37)` 확인, PR #39 리뷰) | - |

응답 시간은 브라우저 개발자 도구 Network 탭의 Time 값이다 (Swagger에 Request duration 표시 설정이 꺼져 있음).

## 7. 미구현·차이

- 로그인·권한 검사 미구현: 요구사항의 "사내 의료인, 개발팀, 연구자 권한" 조건은 로그인 구현 후 적용한다.
- 목록 응답에 X-ray 사진 없음: 요구사항은 X-ray 사진과 결과 목록을 함께 보여 주라고 하지만, 사진은 진료기록 상세 응답의 `xray_image_url`로 화면에 표시한다(팀 결정).
- 목록 범위: 요구사항 문장은 "해당 환자의" 결과 목록이지만, 진료기록 상세 페이지에 표시하므로 진료기록 단위로 조회한다(팀 결정, 프론트 주소와 일치).
- 히트맵 미구현: `heatmap_url`은 항상 `null`이다.
- 동시 요청 중복: DB에 (`record_id`, `ai_model`) 유일 제약이 없어 예측 버튼을 동시에 두 번 누르면 같은 모델 결과가 2개 저장되어 목록에 2개가 보일 수 있다.
- 페이지네이션 없음: 요구사항에 없다.
- 응답 시간(NFR-PRED-002, 3초 이내): A1~A3에서 최대 8 ms, A4·A5 26 ms.
