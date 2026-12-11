# 폐렴 예측 실행 API 명세

> **2026-12-11 변경 (Stage 5 ⑤, 팀장 MJY)**: 이 API는 **승인된 회원(STAFF·ADMIN) 전용**이 됐다. PENDING(승인 대기)은 403. `Authorization: Bearer <access token>`이 필요하며, 토큰 없음·만료는 401 `인증 정보가 유효하지 않습니다.`, 권한이 없으면 403 `권한이 없습니다.`. 처리·응답은 같다. Swagger에서는 Authorize 후 호출한다. 근거는 [Stage 5 설계 ⑤](../stage5_auth/05_환자_진료기록_권한_설계.md) §5.

| 항목 | 내용 |
| --- | --- |
| 요구사항 | REQ-PRED-001 폐렴 예측 실행 |
| 담당 | 문지윤 (`MJY`, moonjy613) — 전신애(`JSA`, yeon080) 결석으로 대신 작성 |
| 브랜치 | `d7-predict` → `day07` |
| 구현 파일 | `app/apis/medical_records.py`, `app/services/ai_analysis_results.py`, `app/repositories/ai_analysis_results.py` |
| 사용하는 공통 코드 | `worker/model.py`(`MODEL_NAME`, `predict_image`), `app/core/files.py`(`xray_path_from_url`), `app/schemas/ai_analysis_results.py`(`AIAnalysisResponse`) |

## 1. 요약

| Method | Endpoint | 정상 응답 | 주요 오류 |
| --- | --- | --- | --- |
| POST | `/api/v1/medical-records/{record_id}/predict` | 200 | 404, 422, 500 |

진료기록 상세 페이지의 `AI 예측 결과보기` 버튼으로 호출한다. 진료기록을 등록할 때 올린 흉부 X-ray를 서버 메모리에 올려 둔 AI 모델에 넣어 폐렴 여부를 예측하고, 결과를 `ai_analysis_results`에 저장한 뒤 반환한다.

같은 진료기록을 같은 모델(`ai_model`)로 이미 예측했다면 **모델을 다시 실행하지 않고** 저장된 결과를 그대로 반환한다. 새로 예측한 경우와 저장된 결과를 반환하는 경우 모두 `200`이며 응답 모양이 같다.

## 2. 요청

| 위치 | 이름 | 타입 | 필수 | 설명 |
| --- | --- | --- | --- | --- |
| Path | `record_id` | integer | 필수 | 진료기록 ID |

Query 매개변수와 요청 본문은 없다. 예측에 쓰는 이미지는 진료기록에 저장된 X-ray이므로 따로 업로드하지 않는다.

```http
POST /api/v1/medical-records/2/predict
```

## 3. 처리 순서

1. `record_id`가 정수가 아니면 FastAPI가 `422`를 반환한다.
2. 진료기록이 없으면 `404 진료기록을 찾을 수 없습니다.`
3. 같은 `record_id` + 같은 `ai_model`(`SimpleCNN-baseline-v1`) 결과가 이미 있으면 **그 결과를 그대로 반환**한다(모델 실행 안 함).
4. 진료기록의 X-ray 주소(`xray_images.image_url`)가 없으면 `404 X-ray 이미지를 찾을 수 없습니다.`
5. 주소(`/media/xray-images/<파일명>`)를 실제 파일 경로로 바꾸고, 파일이 디스크에 없으면 `404 X-ray 이미지를 찾을 수 없습니다.`
6. `predict_image(경로)`로 예측한다. 흑백 → 128×128 → 텐서로 바꿔 모델에 넣고, softmax 확률로 폐렴 여부와 confidence를 계산한다.
7. 결과를 저장한다(`heatmap_url=""`, `ai_model=SimpleCNN-baseline-v1`). `commit` 후 `refresh`로 DB가 채운 `created_at`을 읽어 와 반환한다.

3번을 4·5번보다 먼저 하는 이유: 이미 결과가 있으면 이미지가 필요 없다. 그래서 X-ray 파일이 나중에 지워져도 예전 결과는 계속 보여 줄 수 있고, 모델을 다시 실행하지 않아 빠르다.

모델은 요청마다 읽지 않는다. 서버가 켜질 때(`app/main.py` lifespan) 한 번만 메모리에 올린다.

## 4. 정상 응답

`200 OK`, 예측 결과 객체 1개.

| 필드 | 타입 | 설명 |
| --- | --- | --- |
| `id` | integer | 예측 결과 고유 ID |
| `record_id` | integer | 진료기록 ID |
| `is_pneumonia` | boolean | 폐렴 여부. 모델 출력 2개 중 1번(폐렴) 확률이 더 크면 `true` |
| `confidence` | number | 예측한 쪽의 softmax 확률 × 100, 소수 둘째 자리 (0~100) |
| `heatmap_url` | string \| null | 히트맵 이미지 주소. 이번 구현에서는 만들지 않아 항상 `null` |
| `ai_model` | string | 사용한 모델 이름 |
| `created_at` | datetime 문자열 | 예측 수행 일시 |

실제 응답 (2026-12-08, record 6, `train_0002.png` 정상 사진):

```json
{
  "id": 1,
  "record_id": 6,
  "is_pneumonia": false,
  "confidence": 92.51,
  "heatmap_url": null,
  "ai_model": "SimpleCNN-baseline-v1",
  "created_at": "2026-12-08T08:36:06"
}
```

같은 `record_id`로 다시 호출하면 `id`와 `created_at`이 위와 **똑같은** 응답이 나온다(새로 저장하지 않음).

`confidence` 예시: 모델이 정상 확률 `0.9993`, 폐렴 확률 `0.0007`을 주면 정상(`false`)으로 예측하고 `confidence`는 `99.93`이다. DB 컬럼이 `Numeric(5,2)`(0.00~999.99)이고 프론트가 값 뒤에 `%`를 붙여 보여 주기 때문에 0~100 값으로 저장한다.

## 5. 오류 응답

| HTTP 상태 | 조건 | 응답 본문 |
| --- | --- | --- |
| 404 | 진료기록이 없음 | `{"detail": "진료기록을 찾을 수 없습니다."}` |
| 404 | 진료기록에 X-ray 주소가 없거나 파일이 디스크에 없음 (저장된 결과가 없을 때만) | `{"detail": "X-ray 이미지를 찾을 수 없습니다."}` |
| 422 | `record_id`가 정수가 아님(예: `abc`) | Day05 공통 형식: `{"detail": [{"type": "int_parsing", "loc": ["path", "<redacted>"], "msg": "Input must be a valid integer"}]}`. `record_id`는 Day05 공개 필드 목록(`PUBLIC_LOCATIONS`)에 없어서 이름이 `<redacted>`로 가려진다 |
| 500 | 예상하지 못한 서버·DB·모델 오류 | `{"detail": "서버 내부 오류가 발생했습니다."}` |

## 6. Swagger 확인

확인일: 2026-12-08, 로컬 서버(`d7-predict` 브랜치)

| # | 입력 | 기대 결과 | 결과 |
| --- | --- | --- | --- |
| P1 | 없는 `record_id` (`999999`) | `404`, `진료기록을 찾을 수 없습니다.` | 통과 |
| P2 | X-ray가 있는 `record_id` (`2`), `predict_image` 병합 전 | `500` (`predict_image`가 아직 `NotImplementedError`) | 통과 (병합 전 중간 확인) |
| P3 | `record_id`에 `abc` (Swagger 화면이 정수만 허용해서 curl로 확인: `curl -i -X POST http://127.0.0.1:8000/api/v1/medical-records/abc/predict`) | `422`, `int_parsing` | 통과 (`loc`는 `["path", "<redacted>"]`) |
| P4 | `record_id` `6` (정상 사진 `train_0002.png`), `predict_image` 병합 후 | `200`, `is_pneumonia` `false`, `confidence` `92.51`(사전 계산값), `heatmap_url` `null`, `ai_model` `SimpleCNN-baseline-v1` | 통과 (값 모두 일치) |
| P5 | P4와 같은 `record_id`(`6`)로 다시 호출 (curl) | `200`, `id`·`created_at`이 P4와 같음 | 통과 (`id` `1`, `created_at` `2026-12-08T08:36:06` 동일, 0.017초) |
| P6 | 정상 사진과 폐렴 사진(`train_3275.png`)으로 각각 등록한 진료기록 | 각각 `false`, `true` | 정상 사진은 P4로 확인. 폐렴 사진은 시간 관계상 미실시 (PR #39 리뷰에서 함수 단위로 `(True, 100.0)` 확인) |
| P7 | 응답 시간 (Swagger 기본 화면에 표시되지 않아 curl `%{time_total}`로 측정) | 3000 ms 미만 (NFR-PRED-002) | 통과: 새 예측(`record_id` `2`) 0.019초, 저장된 결과 반환(`record_id` `6`) 0.017초 |

P2는 완성 기능의 결과가 아니라, 1~5번 처리 순서를 통과해 6번(예측)까지 도달했는지 보는 중간 확인이다.

## 7. 미구현·차이

- 권한 검사 미구현: 요구사항의 "사내 의료인, 개발팀, 연구자 권한" 조건은 로그인 구현 후 적용한다.
- 히트맵(Grad-CAM) 미구현: 요구사항에서 선택 사항이다. DB 컬럼이 `NOT NULL`이라 `""`을 저장하고 응답에서는 `null`로 바꾼다.
- 동시 요청 중복: `(record_id, ai_model)`에 유일 제약이 없어, 같은 진료기록을 **동시에** 두 번 요청하면 결과가 2개 저장될 수 있다. 이때도 3번 조회는 가장 먼저 저장된 1개를 반환하므로 오류는 나지 않는다.
- 모델 성능(NFR-PRED-001): Sample baseline 모델(2 epoch)을 사용하며 Recall ≥ 0.90 충족 여부는 검증하지 않았다. 자세한 내용은 `docs/api_specs/ai_model.md`.
- 응답 시간(NFR-PRED-002, 3초 이내): 로컬 1회 측정으로 새 예측 0.019초, 저장된 결과 반환 0.017초. 모델을 서버 시작 시 한 번만 올리기 때문에 요청에는 모델 적재 시간이 포함되지 않는다. 동시 요청이 많은 상황은 측정하지 않았다.
- X-ray가 아닌 이미지: `record_id` `2`는 Day06에 X-ray가 아닌 임의의 png로 등록한 진료기록인데, 모델은 `is_pneumonia` `true`, `confidence` `100.0`을 반환했다. 모델은 입력이 흉부 X-ray인지 판별하지 못하므로 confidence가 높아도 결과를 그대로 믿으면 안 된다. 업로드 단계의 이미지 검증은 이번 범위에 없다.
