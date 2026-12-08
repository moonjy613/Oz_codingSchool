from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import MedicalRecordNotFoundError, XrayImageNotFoundError
from app.core.files import xray_path_from_url
from app.repositories import ai_analysis_results as ai_analysis_repository
from app.repositories import medical_records as medical_record_repository
from app.schemas.ai_analysis_results import AIAnalysisResponse
from worker.model import MODEL_NAME, predict_image


async def predict(db: AsyncSession, record_id: int) -> AIAnalysisResponse:
    """진료기록의 X-ray로 폐렴을 예측한다. 같은 모델 결과가 있으면 추론 없이 그대로 반환."""
    
    # 1. 진료기록 확인: medical_record_repository.get_medical_record_by_id → None이면 MedicalRecordNotFoundError
    record = await medical_record_repository.get_medical_record_by_id(db, record_id)
    if record is None:
        raise MedicalRecordNotFoundError()

    # 2. 같은 모델로 이미 예측했으면 모델을 돌리지 않고 그대로 반환 (REQ-PRED-001)
    # ai_analysis_repository.get_by_record_and_model(db, record_id, MODEL_NAME) → 있으면 AIAnalysisResponse.model_validate(결과) 반환
    existing = await ai_analysis_repository.get_by_record_and_model(db, record_id, MODEL_NAME)
    if existing is not None:
        return AIAnalysisResponse.model_validate(existing)

    # 3. 진료기록의 X-ray 주소 확인
    # medical_record_repository.get_xray_image_url_by_record → None이면 XrayImageNotFoundError
    image_url = await medical_record_repository.get_xray_image_url_by_record(db, record_id)
    if image_url is None:
        raise XrayImageNotFoundError()

    # 4. 주소 → 실제 파일 경로, 파일이 디스크에 있는지 확인
    # xray_path_from_url(주소) → .exists()가 False면 XrayImageNotFoundError
    image_path = xray_path_from_url(image_url)
    if not image_path.exists():
        raise XrayImageNotFoundError()

    # 5. 예측 → 저장 → 확정
    # predict_image(경로) → create_analysis(heatmap_url="", ai_model=MODEL_NAME)
    #    → await db.commit() → await db.refresh(결과) → AIAnalysisResponse.model_validate(결과) 반환
    is_pneumonia, confidence = predict_image(image_path)
    analysis = await ai_analysis_repository.create_analysis(
        db,
        record_id=record_id,
        is_pneumonia=is_pneumonia,
        confidence=confidence,
        heatmap_url="",          # 히트맵 미생성: DB는 빈 값 금지라 "" 저장, 응답에서는 null
        ai_model=MODEL_NAME,
    )
    await db.commit()
    await db.refresh(analysis)   # DB가 채운 created_at 읽어 오기
    return AIAnalysisResponse.model_validate(analysis)


async def list_by_record(db: AsyncSession, record_id: int) -> list[AIAnalysisResponse]:
    """진료기록의 예측 결과 목록(최신순). 결과가 없으면 []."""
    # 1. 진료기록이 없으면 MedicalRecordNotFoundError
    record = await medical_record_repository.get_medical_record_by_id(db, record_id)
    if record is None:
        raise MedicalRecordNotFoundError()

    # 2. ai_analysis_repository.list_by_record → 각각 AIAnalysisResponse.model_validate로 변환해 반환
    results = await ai_analysis_repository.list_by_record(db, record_id)
    return [AIAnalysisResponse.model_validate(result) for result in results]