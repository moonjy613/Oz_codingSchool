# AI 폐렴 예측 모델 명세

| 항목 | 내용 |
| --- | --- |
| 요구사항 | 과제 ① 예측 코드 + NFR-PRED-001 모델 평가 기준 |
| 담당 | 김지혜 (`KJH`, officialkimmy92) |
| 브랜치 | `d7-model-predict` → `day07` |
| 구현 파일 | `worker/model.py` |

## 1. 사용 모델

| 항목 | 내용 |
| --- | --- |
| 모델 | 과제 제공 Sample 모델 `SimpleCNN` (Baseline 노트북과 같은 구조, 2 epoch 학습) |
| 모델 이름 | `SimpleCNN-baseline-v1` (`MODEL_NAME`, DB `ai_analysis_results.ai_model`에 저장) |
| 파일 | `worker/models/model_state_dict.pth` (가중치만 있는 파일) |
| 구조 | 합성곱(1→16) → ReLU → 최대 풀링 → 합성곱(16→32) → ReLU → 최대 풀링 → 펼치기 → 선형(32768 → 2) |
| 출력 | 점수 2개. **0번 = 정상, 1번 = 폐렴** (학습 라벨과 같음) |
| 불러오기 | `SimpleCNN()` 설계도를 만들고 `torch.load(..., map_location="cpu", weights_only=True)`로 가중치를 채운 뒤 `eval()` (팀장 `load_model`) |

> 비유: 가중치 파일 = 부품 상자, `SimpleCNN` = 조립 설명서. 가중치만 있는 파일은 설명서가 꼭 있어야 조립(불러오기)할 수 있다. 대신 파일 안에 코드가 들어 있지 않아 안전하다(`weights_only=True`).

## 2. 전처리

학습할 때와 **똑같이** 바꿔야 모델이 제대로 판단한다. 순서가 하나라도 다르면 결과가 틀어진다.

| 순서 | 코드 | 하는 일 |
| --- | --- | --- |
| 1 | `Image.open(path).convert("L")` | 흑백 1채널로 열기 (컬러 PNG, JPG도 흑백으로 통일) |
| 2 | `transforms.Grayscale()` | 흑백 확인 |
| 3 | `transforms.Resize((128, 128))` | 크기를 128×128로 맞추기 |
| 4 | `transforms.ToTensor()` | 0~255 밝기 → 0~1 숫자 표. **Normalize는 하지 않음** (학습 때도 안 함) |
| 5 | `.unsqueeze(0)` | 맨 앞에 "사진 1장" 차원 추가 → 모양 `(1, 1, 128, 128)` |

**크기를 128×128로 맞추는 이유**: 마지막 선형 계층이 숫자 32×32×32 = 32,768개를 받도록 고정되어 있다. 128 → 풀링 2번 → 32이기 때문이다. 224×224를 그대로 넣으면 56×56이 되어 숫자 개수가 맞지 않아 오류가 난다. 그래서 어떤 크기 사진이 들어와도 `Resize`로 128×128로 바꾼다.

## 3. 예측 함수 입출력

```python
predict_image(image_path: str | Path) -> tuple[bool, float]
```

| 구분 | 내용 | 예 |
| --- | --- | --- |
| 입력 | X-ray 파일 경로 (`.png`, `.jpg`, `.jpeg`) | `media/xray-images/abc.png` |
| 출력 1 `is_pneumonia` | 두 확률 중 더 큰 쪽이 1번(폐렴)이면 `True` | `True` |
| 출력 2 `confidence` | 예측한 쪽 확률 × 100, 소수 둘째 자리 (0~100) | `0.948` → `94.8` |

처리 순서

1. 흑백으로 이미지 열기
2. `TRANSFORM` 적용 + `unsqueeze(0)` → `(1, 1, 128, 128)`
3. `get_model()`로 메모리의 모델을 꺼내 `torch.no_grad()` 안에서 실행 → 점수 2개
4. `torch.softmax(점수, dim=1)` → 합이 1인 확률 2개
5. 더 큰 쪽 번호가 `PNEUMONIA_INDEX`(1)이면 `is_pneumonia = True`
6. `confidence = round(예측한 쪽 확률 × 100, 2)`
7. `(is_pneumonia, confidence)` 반환

- `torch.no_grad()`: 학습이 아니라 기울기 계산이 필요 없으므로 끈다 → 더 빠르고 메모리를 덜 쓴다.
- confidence를 × 100 하는 이유: DB 칸이 `Numeric(5,2)`(최대 999.99)이고, 프론트가 숫자 뒤에 `%`를 붙여 보여 준다.
- 파일이 없거나 깨졌을 때 오류는 이 함수가 처리하지 않는다. 파일 존재 확인은 예측 실행 API(Service 4번)가 먼저 한다.

## 4. NFR-PRED-001 평가 기준과 현재 모델의 한계

**4가지 경우** (환자 쪽에서 보면)

| | AI: 폐렴 | AI: 정상 |
| --- | --- | --- |
| **실제 폐렴** | TP (제대로 찾음) | **FN (놓침, 가장 위험)** |
| **실제 정상** | FP (괜히 의심) | TN (제대로 정상) |

**기준**

| 지표 | 계산식 | 뜻 | 기준 |
| --- | --- | --- | --- |
| Recall (민감도) | TP / (TP + FN) | 실제 폐렴 환자 중 AI가 찾아낸 비율 | **≥ 0.90 (최소)**, 목표 0.95 — **주 지표** |
| Accuracy (정확도) | (TP + TN) / 전체 | 전체 중 맞힌 비율 | ≥ 0.80 ~ 0.90 — 보조 지표 |

**Recall을 더 중요하게 보는 이유**: 정상인을 폐렴으로 의심(FP)하면 추가 검사로 바로잡을 수 있다. 하지만 폐렴 환자를 정상으로 놓치면(FN) 치료가 늦어져 환자에게 직접 해가 된다. 임상에서 선별 검사는 "놓치지 않는 것"이 먼저다.

**Accuracy만 보면 안 되는 이유**: 학습 데이터는 폐렴이 약 74%(5,216장 중 3,875장)다. 모든 사진을 무조건 "폐렴"이라고 해도 Accuracy가 약 0.74가 나온다. 그래서 Accuracy는 보조로만 본다.

**현재 모델의 한계**

| 항목 | 내용 |
| --- | --- |
| 간이 검증 (팀장) | 학습 이미지 50장(정상 25, 폐렴 25): Accuracy 0.96, Recall 0.96 |
| 한계 1 | 위 50장은 모델이 **학습에 쓴 사진**이라 실제 성능보다 높게 나온다 (시험 문제를 미리 본 셈) |
| 한계 2 | 공식 test 624장은 라벨이 없어 Recall ≥ 0.90을 **직접 검증할 수 없다** |
| 한계 3 | 2 epoch만 학습한 baseline 모델이다 |
| 결론 | **baseline 모델, 실제 성능 미검증.** 실제 진료에 쓰려면 학습에 쓰지 않은 라벨 있는 데이터로 Recall·Accuracy를 측정해 기준을 넘는 모델로 바꿔야 한다. 모델을 바꾸면 `MODEL_NAME`도 바꾼다 |

## 5. 확인 결과

서버 없이 터미널에서 확인했다.

```bash
uv run --no-sync python -c "from worker.model import predict_image; print(predict_image('media/xray-images/파일이름.png'))"
```

**테스트용 X-ray (팀장 제공)**

| 사진 | 실제 | 결과 `(is_pneumonia, confidence)` | 판정 |
| --- | --- | --- | --- |
| `train_1091.png` | 정상 | `(False, 99.93)` | TN (맞힘) |
| `train_3275.png` | 폐렴 | `(True, 100.0)` | TP (맞힘) |
| `train_1597.png` | 폐렴 | `(False, 79.37)` | **FN 예시** (폐렴인데 정상으로 예측) |

**그 밖의 확인**

| 확인 | 결과 |
| --- | --- |
| 반환 모양 | `(bool, float)`, confidence 0~100 소수 둘째 자리 |
| 같은 사진 두 번 | 결과가 똑같음 (`eval()` + 같은 전처리) |
| 다른 크기·형식 (1000×800 흑백, 224×224 컬러, PNG, JPG) | 모두 128×128로 바뀌어 정상 예측 |
| 예측 1번 시간 (모델을 올린 뒤) | 모델 적재 후 단일 추론은 수 ms 수준. DB 조회·저장과 응답 처리를 포함한 API 전체 응답 시간은 통합 후 측정 (설계서 9절: 새 예측 0.019초) |
| 자동 테스트 | `uv run --no-sync python -B -m unittest discover -s tests -v` 전부 OK |