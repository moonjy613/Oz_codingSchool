# Day07 폐렴 예측 API 설계

| 항목 | 내용 |
| --- | --- |
| 과제 | FastAPI Stage 7 · AI 모델을 활용한 폐렴 예측 |
| 요구사항 | REQ-PRED-001, REQ-PRED-002, NFR-PRED-001, NFR-PRED-002 (7일차 AI 폐렴 예측 사용자 요구사항 정의서) |
| 통합 브랜치 | `day07` → `main` |
| 버전 | v1.1 (2026-12-11, Stage 5 권한 반영 안내) |
| 작성 | 문지윤(팀장, 통합), 김지혜(모델), 권지수(목록), 문지윤(예측 실행, 전신애 결석으로 대신) |

> **v1.1 변경 안내 (2026-12-11, 팀장 MJY)**: 본문은 Day07 제출 당시 내용이다. Stage 5 ⑤에서 예측 실행·결과 목록 2개 API에 **로그인과 권한 검사**를 적용했다. STAFF·ADMIN만 호출할 수 있고(부서 무관), 토큰 없음·만료는 401, PENDING은 403이다. 근거는 [Stage 5 설계 ⑤](stage5_auth/05_환자_진료기록_권한_설계.md), 요약은 [5일차 문서 §14](5일차_USER_API_설계.md#14-stage-5-로그인인증-추가-v11).

## 1. 개요

1. X-ray를 입력으로 받는 AI 모델의 예측 코드를 작성한다. (과제 ①, `worker/models/`, `worker/model.py`)
2. 진료기록의 폐렴 예측 실행 API와 예측 결과 목록 조회 API를 설계한다. (과제 ②, 이 문서)
3. 설계한 API를 구현해 업로드된 흉부 X-ray로 예측한 결과를 응답한다. (과제 ③)

제출 경로는 `docs/7일차_폐렴예측_API_설계.md`다. 개인 명세는 `docs/api_specs/`의 `ai_model.md`, `predict.md`, `analysis_list.md`에 있다.

## 2. API 요약

| 메서드 | 경로 | 요구사항 | 정상 응답 | 주요 오류 | 담당 |
| --- | --- | --- | --- | --- | --- |
| POST | `/api/v1/medical-records/{record_id}/predict` | REQ-PRED-001 | 200 | 404 (진료기록 또는 X-ray 없음), 422 | 문지윤 (전신애 몫 대신) |
| GET | `/api/v1/medical-records/{record_id}/analyses` | REQ-PRED-002 | 200 | 404 (진료기록 없음), 422 | 권지수 |

두 경로는 프론트 `static/apis.js`의 `predictPneumonia`, `getMedicalRecordAnalyses`가 이미 호출하는 주소와 같다.

## 3. 데이터 모델

새 테이블·컬럼이 없어 **마이그레이션을 만들지 않았다.** Day04에 만든 `ai_analysis_results`를 그대로 사용한다.

| `ai_analysis_results` 컬럼 | 타입 | NULL 허용 | 제약 및 기본값 |
| --- | --- | --- | --- |
| `id` | BIGINT | 아니요 | 기본 키, 자동 증가 |
| `record_id` | BIGINT | 아니요 | `medical_records.id` 외래 키, 삭제 시 CASCADE, 인덱스 |
| `is_pneumonia` | BOOLEAN | 아니요 | 폐렴 예측 여부 |
| `confidence` | NUMERIC(5, 2) | 아니요 | 예측 신뢰도 (0~100으로 저장) |
| `heatmap_url` | VARCHAR(255) | 아니요 | 히트맵 주소 (미구현이라 `""` 저장) |
| `ai_model` | VARCHAR(50) | 아니요 | 예측에 사용한 모델명 |
| `created_at` | DATETIME | 아니요 | 서버 기본값 `CURRENT_TIMESTAMP` |
| `updated_at` | DATETIME | 예 | 업데이트 시 `CURRENT_TIMESTAMP` |

## 4. 공통 업무 정책

- 같은 `record_id`와 `ai_model`의 결과가 있으면 모델을 다시 실행하지 않고 기존 결과를 반환한다. (REQ-PRED-001)
- `confidence`는 예측 클래스의 softmax 확률에 100을 곱하고 소수 둘째 자리로 반올림한다. (예: `0.9251` → `92.51`)
- 히트맵 생성은 미구현 상태다. DB에는 빈 문자열(`""`)을 저장하고 응답에는 `null`을 반환한다.
- 서버 시작 시(`app/main.py` lifespan) 모델을 CPU 메모리에 한 번 적재한다. 요청마다 모델 파일을 읽지 않는다.

## 5. AI 모델

| 항목 | 내용 |
| --- | --- |
| 모델 | 과제 제공 Sample 모델 `SimpleCNN` (Baseline 노트북과 같은 구조, 2 epoch 학습) |
| 파일 | `worker/models/model_state_dict.pth` (가중치만 있는 파일) |
| 불러오기 | `SimpleCNN()`을 만들고 `torch.load(..., map_location="cpu", weights_only=True)` → `load_state_dict` → `eval()` |
| 구조 | 합성곱(1→16) → ReLU → 최대 풀링 → 합성곱(16→32) → ReLU → 최대 풀링 → 펼치기 → 선형(32768 → 2) |
| 전처리 | 흑백(`convert("L")`) → `Resize((128, 128))` → `ToTensor()` (0~1), **Normalize 없음** (학습과 동일) |
| 출력 | 점수 2개, 클래스 0 = 정상, 1 = 폐렴 |
| 모델 이름 | `MODEL_NAME = "SimpleCNN-baseline-v1"` |
| 예측 함수 | `predict_image(image_path) -> (is_pneumonia: bool, confidence: float)` |

**구조 포함 파일(`model.pth`) 대신 가중치 파일을 쓴 이유**: `model.pth`는 학습 노트북의 `__main__.SimpleCNN`을 찾도록 저장되어 FastAPI 서버에서 바로 열리지 않고, 열려면 `weights_only=False`로 파일 안의 코드를 실행해야 해 보안상 불리하다. 두 파일의 가중치는 바이트 단위로 같다.

### NFR-PRED-001 평가 기준과 현재 모델의 한계

| 지표 | 계산식 | 기준 |
| --- | --- | --- |
| Recall (민감도, 주 지표) | TP / (TP + FN) | ≥ 0.90 (최소), 목표 0.95 |
| Accuracy (보조 지표) | (TP + TN) / 전체 | ≥ 0.80 ~ 0.90 |

- FN(폐렴 환자를 정상으로 판정)이 가장 위험하므로 Recall을 주 지표로 본다. 학습 데이터는 폐렴이 약 74%(5,216장 중 3,875장)여서 모두 "폐렴"이라고 해도 Accuracy가 약 0.74가 나오므로, Accuracy는 보조로만 본다.
- 간이 검증: 학습 이미지 50장(정상 25, 폐렴 25)에서 Accuracy 0.96, Recall 0.96. 모델이 학습에 쓴 이미지라 실제 성능보다 높게 나온다.
- 공식 test 624장은 라벨이 없어 Recall ≥ 0.90 충족 여부를 **검증하지 못했다.** 결론: baseline 모델, 실제 성능 미검증.
- 같은 모델로 확인한 FN 예시: `train_1597.png`(실제 폐렴) → `(False, 79.37)`.

자세한 내용은 `docs/api_specs/ai_model.md` 참고.

## 6. API 상세

### API 1. 폐렴 예측 실행 (REQ-PRED-001)

`POST /api/v1/medical-records/{record_id}/predict` · 요청 본문 없음 · 상세: `docs/api_specs/predict.md`

처리 순서

1. `record_id`가 정수가 아니면 `422`
2. 진료기록이 없으면 `404 진료기록을 찾을 수 없습니다.`
3. 같은 `record_id` + `ai_model` 결과가 있으면 그대로 반환 (모델 실행 안 함)
4. 진료기록의 X-ray 주소가 없으면 `404 X-ray 이미지를 찾을 수 없습니다.`
5. 주소를 파일 경로로 바꾸고 파일이 없으면 `404 X-ray 이미지를 찾을 수 없습니다.`
6. `predict_image` 실행 → 결과 저장(`heatmap_url=""`) → `commit` → `refresh` → 반환

3번을 4·5번보다 먼저 하는 이유: 결과가 이미 있으면 이미지가 필요 없으므로, X-ray 파일이 지워져도 예전 결과를 보여 줄 수 있고 모델을 다시 실행하지 않아 빠르다.

응답 예시 (record 6, 정상 사진 `train_0002.png`)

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

### API 2. 예측 결과 목록 (REQ-PRED-002)

`GET /api/v1/medical-records/{record_id}/analyses` · 요청 본문 없음 · 상세: `docs/api_specs/analysis_list.md`

처리 순서

1. `record_id`가 정수가 아니면 `422`
2. 진료기록이 없으면 `404 진료기록을 찾을 수 없습니다.`
3. 해당 진료기록의 결과를 `created_at` 내림차순, 같으면 `id` 내림차순으로 조회
4. 각 결과를 응답 형식으로 변환 (`heatmap_url` `""` → `null`), 결과가 없으면 `[]`

DB만 조회하며 모델을 실행하지 않는다. 진료기록 존재를 먼저 확인해야 "예측을 아직 안 한 기록"(`[]`)과 "없는 기록"(404)을 구분할 수 있다.

응답 필드는 API 1과 같은 객체의 배열이다: `id`, `record_id`, `is_pneumonia`, `confidence`, `heatmap_url`, `ai_model`, `created_at` (요구사항의 고유 ID, 폐렴 여부, Confidence, Hitmap Image URL, 예측 수행 일시, 사용한 모델에 대응).

## 7. 공통 오류 처리

| HTTP 상태 | 조건 | 메시지 |
| --- | --- | --- |
| 404 | 진료기록 없음 | 진료기록을 찾을 수 없습니다. |
| 404 | X-ray 주소 또는 파일 없음 (예측 실행, 저장된 결과가 없을 때) | X-ray 이미지를 찾을 수 없습니다. |
| 422 | `record_id`가 정수가 아님 | Day05 공통 형식. `record_id`는 공개 필드 목록에 없어 `loc`가 `["path", "<redacted>"]`로 표시된다 |
| 500 | 예상하지 못한 서버·DB·모델 오류 | 서버 내부 오류가 발생했습니다. |

422와 500 응답은 5일차 문서의 공통 오류 형식을 따른다.

## 8. 계층별 구성

| 계층 | 파일 | 역할 | 담당 |
| --- | --- | --- | --- |
| Worker | `worker/model.py` | 모델 구조, 적재(`load_model`, `get_model`), 이미지 예측(`predict_image`) | 팀장(적재), 김지혜(예측) |
| API | `app/apis/medical_records.py` | 요청 라우팅, 예외 → HTTP 응답 | 문지윤, 권지수 |
| Service | `app/services/ai_analysis_results.py` | 진료기록과 X-ray 확인, 기존 결과 재사용, 예측 및 결과 저장, 목록 변환 | 문지윤, 권지수 |
| Repository | `app/repositories/ai_analysis_results.py` | 예측 결과 조회·등록·목록 | 문지윤, 권지수 |
| Schema | `app/schemas/ai_analysis_results.py` | 응답 변환 (`confidence` 숫자, `heatmap_url` `""` → `null`) | 팀장 |
| 공통 | `app/main.py`(lifespan), `app/core/files.py`(`xray_path_from_url`), `app/core/exceptions.py`(`XrayImageNotFoundError`) | 모델 적재, 주소 → 경로, 예외 | 팀장 |

## 9. 테스트 및 검증

환경: macOS, Python 3.14.6, torch 2.15.0, torchvision 0.29.2, pillow 13.0.0, MySQL 8.0 (Docker), 확인일 2026-12-08

| 구분 | 확인 | 결과 |
| --- | --- | --- |
| 자동 테스트 | `uv run --no-sync python -B -m unittest discover -s tests -v` (앱 시작·모델 적재 포함) | 25개 OK |
| 모델 함수 (PR #39 리뷰) | 정답을 아는 학습 이미지 4장을 사전 계산값과 비교, 같은 이미지 2회 동일 | 4장 모두 일치, 반환 타입 `bool`·`float` |
| 예측 실행 P1 | 없는 `record_id`(999999) | 404 통과 |
| 예측 실행 P3 | `record_id` `abc` (curl) | 422 통과 |
| 예측 실행 P4 | record 6 (정상 사진) | 200, `false`, `92.51`, `heatmap_url` `null` (사전 계산값과 일치) |
| 예측 실행 P5 | record 6 재호출 | `id`, `created_at` 동일 (재추론 없음) |
| 결과 목록 A1~A3 | 예측 전 기록 / 없는 기록 / `abc` | `[]` / 404 / 422 통과 |
| 결과 목록 A4 | 예측 후 record 6 조회 (day07 + PR #38 병합 상태, curl) | 200, 결과 1개, `heatmap_url` `null`, `ai_model` `SimpleCNN-baseline-v1` 통과 |
| 결과 목록 A5 | record 6을 예측 실행 2회(P4, P5) 한 뒤 조회 | 여전히 1개, `id` `1`, `created_at` `2026-12-08T08:36:06` 그대로 통과 |
| 결과 목록 A6 | FN 예시(`train_1597.png`) 진료기록 | 시간 관계상 API로는 미실시. 함수 단위로 `(False, 79.37)` 확인 (PR #39 리뷰) |
| NFR-PRED-002 응답 시간 | curl `%{time_total}` | 새 예측 0.019초, 저장된 결과 반환 0.017초, 목록 최대 8 ms → 3초 이내 |

자세한 확인 표는 각 명세의 Swagger 확인 절(P1~P7, A1~A6)을 따른다.

## 10. 요구사항 대비 미구현·차이

- ~~**권한 검사 미구현**: 요구사항의 "사내 의료인, 개발팀, 연구자 권한" 조건은 로그인 구현 후 적용한다. (Day06과 같음)~~ → **v1.1: 해결** (Stage 5 ⑤, STAFF·ADMIN 허용, PENDING 403)
- **히트맵 미구현**: 요구사항에서 선택 사항. `heatmap_url`은 항상 `null`이다.
- **동시 요청 중복 가능**: (`record_id`, `ai_model`) 유일 제약이 없어 동시에 두 번 요청하면 결과가 2개 저장될 수 있다. 예측 실행은 가장 먼저 저장된 1개를 반환한다.
- **모델 성능 미검증**: Baseline은 2 epoch 학습했고 test 라벨이 없어 Recall ≥ 0.90을 검증하지 못했다.
- **X-ray가 아닌 이미지**: Day06에 임의의 png로 등록한 record 2를 모델이 폐렴 100%로 판정했다. 모델은 입력이 흉부 X-ray인지 판별하지 못하며, 업로드 단계의 이미지 검증은 이번 범위에 없다.
- **목록 범위·X-ray 사진**: 요구사항은 "해당 환자의" X-ray와 결과 목록이지만, 진료기록 상세 페이지에 표시하므로 진료기록 단위로 조회하고 사진은 진료기록 상세 응답의 `xray_image_url`로 보여 준다. (팀 결정, 프론트 주소와 일치)
- **`develop` 브랜치**: 원문은 main 또는 develop. 팀은 `day07` → `main` 방식으로 병합한다.
