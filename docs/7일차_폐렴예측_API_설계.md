# Day07 폐렴 예측 API 설계

## 1. 개요

1. X-ray를 입력으로 받는 AI 모델의 예측 코드를 작성한다.
2. 진료기록의 폐렴 예측 실행 API와 예측 결과 목록 조회 API를 설계하고 구현한다.
3. API와 모델을 검증한 뒤 통합 설계 문서를 제출한다.

제출 경로는 `docs/7일차_폐렴예측_API_설계.md`다.

## 2. API 요약

| 메서드 | 경로 | 정상 응답 | 주요 오류 |
| --- | --- | --- | --- |
| POST | `/api/v1/medical-records/{record_id}/predict` | 200 | 404 (진료기록 또는 X-ray 없음) |
| GET | `/api/v1/medical-records/{record_id}/analyses` | 200 | 404 (진료기록 없음) |

## 3. 데이터 모델

| `ai_analysis_results` 컬럼 | 타입 | NULL 허용 | 제약 및 기본값 |
| --- | --- | --- | --- |
| `id` | BIGINT | 아니요 | 기본 키, 자동 증가 |
| `record_id` | BIGINT | 아니요 | `medical_records.id` 외래 키, 삭제 시 CASCADE, 인덱스 |
| `is_pneumonia` | BOOLEAN | 아니요 | 폐렴 예측 여부 |
| `confidence` | NUMERIC(5, 2) | 아니요 | 예측 신뢰도 |
| `heatmap_url` | VARCHAR(255) | 아니요 | 히트맵 주소 |
| `ai_model` | VARCHAR(50) | 아니요 | 예측에 사용한 모델명 |
| `created_at` | DATETIME | 아니요 | 서버 기본값 `CURRENT_TIMESTAMP` |
| `updated_at` | DATETIME | 예 | 업데이트 시 `CURRENT_TIMESTAMP` |

## 4. 공통 업무 정책

- 같은 `record_id`와 `ai_model`의 결과가 있으면 기존 결과를 반환한다.
- `confidence`는 예측 클래스의 softmax 확률에 100을 곱하고 소수 둘째 자리로 반올림한다.
- 히트맵 생성은 미구현 상태다. DB에는 빈 문자열(`""`)을 저장하고 응답에는 `null`을 반환한다.
- 서버 시작 시 모델을 CPU 메모리에 한 번 적재한다.

## 5. AI 모델

- 가중치 파일은 `worker/models/model_state_dict.pth`에 둔다.
- `SimpleCNN`은 합성곱, ReLU, 최대 풀링을 두 번 적용한 다음 펼침과 선형 계층으로 두 클래스의 점수를 출력한다.
- 입력은 흑백으로 변환하고 128×128로 리사이즈한 뒤 0~1 텐서로 바꾼다. 추가 정규화는 생략한다.
- 클래스 0은 정상이고 클래스 1은 폐렴이다.
- `MODEL_NAME`은 `SimpleCNN-baseline-v1`이다.

<!-- TODO [KJH] api_specs/ai_model.md 통합 -->

## 6. API 상세

### API 1. 폐렴 예측 실행 (REQ-PRED-001)

<!-- TODO [JSA] -->

### API 2. 예측 결과 목록 (REQ-PRED-002)

<!-- TODO [KJS] -->

## 7. 공통 오류 처리

| HTTP 상태 | 조건 | 메시지 |
| --- | --- | --- |
| 404 | 진료기록 없음 | 진료기록을 찾을 수 없습니다. |
| 404 | X-ray 주소 또는 파일 없음 | X-ray 이미지를 찾을 수 없습니다. |

422와 500 응답은 5일차 문서의 공통 오류 형식을 따른다.

## 8. 계층별 구성

| 계층 | 파일 | 역할 |
| --- | --- | --- |
| Worker | `worker/model.py` | 모델 적재와 이미지 예측 |
| API | `app/apis/medical_records.py` | 요청 라우팅 및 HTTP 응답 |
| Service | `app/services/ai_analysis_results.py` | 진료기록과 X-ray 확인, 기존 결과 재사용, 예측 및 결과 저장 |
| Repository | `app/repositories/ai_analysis_results.py` | 예측 결과 조회 및 등록 |
| Schema | `app/schemas/ai_analysis_results.py` | 예측 응답 변환 |

## 9. 테스트 및 검증

<!-- TODO [MJY] 통합 후 기록 (응답 시간 포함) -->

## 10. 요구사항 대비 미구현·차이

- 권한 검사 미구현.
- 히트맵 미구현.
- 유일 제약이 없어 동시 요청 시 중복 저장이 가능하다.
- 모델 성능은 미검증 상태다. Baseline은 2 epoch 학습했고 테스트 라벨이 없다.
