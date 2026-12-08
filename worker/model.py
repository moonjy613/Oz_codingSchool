"""폐렴 예측 모델: 구조 정의, 메모리 적재, 이미지 예측."""
from pathlib import Path

import torch
import torch.nn as nn
from PIL import Image
from torchvision import transforms

MODEL_NAME = "SimpleCNN-baseline-v1"          # ai_analysis_results.ai_model에 저장되는 이름 (50자 이내)
MODEL_PATH = Path(__file__).resolve().parent / "models" / "model_state_dict.pth"

# 학습(Baseline 노트북)과 똑같은 전처리: 흑백 → 128x128 → 0~1 텐서, Normalize 없음
TRANSFORM = transforms.Compose([
    transforms.Grayscale(),
    transforms.Resize((128, 128)),
    transforms.ToTensor(),
])

PNEUMONIA_INDEX = 1   # 학습 라벨: 0 = 정상, 1 = 폐렴


class SimpleCNN(nn.Module):
    # Baseline 노트북과 같은 구조여야 state_dict를 불러올 수 있다
    def __init__(self):
        super().__init__()
        self.conv = nn.Sequential(
            nn.Conv2d(1, 16, 3, padding=1), nn.ReLU(), nn.MaxPool2d(2),
            nn.Conv2d(16, 32, 3, padding=1), nn.ReLU(), nn.MaxPool2d(2),
        )
        self.fc = nn.Sequential(nn.Flatten(), nn.Linear(32 * 32 * 32, 2))

    def forward(self, x):
        return self.fc(self.conv(x))


_model: SimpleCNN | None = None


def load_model() -> SimpleCNN:
    """가중치 파일을 CPU로 안전하게(weights_only=True) 불러와 메모리에 올린다. 서버 시작 시 1회 호출."""
    global _model
    model = SimpleCNN()
    state_dict = torch.load(MODEL_PATH, map_location="cpu", weights_only=True)
    model.load_state_dict(state_dict)
    model.eval()
    _model = model
    return model


def get_model() -> SimpleCNN:
    """메모리에 올린 모델을 반환한다. 아직 없으면 이때 load_model()을 호출한다."""
    return load_model() if _model is None else _model


def predict_image(image_path: str | Path) -> tuple[bool, float]:
    """X-ray 이미지 경로를 받아 (폐렴 여부, confidence 0~100 소수 둘째 자리)를 반환한다."""
    # TODO [KJH] 아래 순서대로 채우기
    # 1. Image.open(image_path).convert("L")로 흑백 이미지 열기
    # 2. TRANSFORM 적용 후 unsqueeze(0)로 배치 차원 추가 → 모양 (1, 1, 128, 128)
    # 3. model = get_model(), torch.no_grad() 안에서 model(x) 실행 → 점수 2개
    # 4. torch.softmax(점수, dim=1)로 확률 2개로 바꾸기
    # 5. 더 큰 쪽 번호가 PNEUMONIA_INDEX(1)이면 is_pneumonia = True
    # 6. confidence = 예측한 쪽 확률 × 100, round(..., 2)
    # 7. return is_pneumonia, confidence
    raise NotImplementedError("TODO [KJH] predict_image")
