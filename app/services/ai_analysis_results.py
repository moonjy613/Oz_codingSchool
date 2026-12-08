from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import MedicalRecordNotFoundError, XrayImageNotFoundError
from app.core.files import xray_path_from_url
from app.repositories import ai_analysis_results as ai_analysis_repository
from app.repositories import medical_records as medical_record_repository
from app.schemas.ai_analysis_results import AIAnalysisResponse
from worker.model import MODEL_NAME, predict_image


async def predict(db: AsyncSession, record_id: int) -> AIAnalysisResponse:
    """진료기록의 X-ray로 폐렴을 예측한다. 같은 모델 결과가 있으면 추론 없이 그대로 반환."""
    # TODO [JSA] 아래 순서 그대로
    # 1. medical_record_repository.get_medical_record_by_id → None이면 MedicalRecordNotFoundError
    # 2. ai_analysis_repository.get_by_record_and_model(db, record_id, MODEL_NAME) → 있으면 AIAnalysisResponse.model_validate(결과) 반환
    # 3. medical_record_repository.get_xray_image_url_by_record → None이면 XrayImageNotFoundError
    # 4. xray_path_from_url(주소) → .exists()가 False면 XrayImageNotFoundError
    # 5. predict_image(경로) → create_analysis(heatmap_url="", ai_model=MODEL_NAME)
    #    → await db.commit() → await db.refresh(결과) → AIAnalysisResponse.model_validate(결과) 반환
    raise NotImplementedError("TODO [JSA] predict")


async def list_by_record(db: AsyncSession, record_id: int) -> list[AIAnalysisResponse]:
    """진료기록의 예측 결과 목록(최신순). 결과가 없으면 []."""
    # 1. 진료기록이 없으면 MedicalRecordNotFoundError
    record = await medical_record_repository.get_medical_record_by_id(db, record_id)
    if record is None:
        raise MedicalRecordNotFoundError()

    # 2. ai_analysis_repository.list_by_record → 각각 AIAnalysisResponse.model_validate로 변환해 반환
    results = await ai_analysis_repository.list_by_record(db, record_id)
    return [AIAnalysisResponse.model_validate(result) for result in results]