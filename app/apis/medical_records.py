from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import require_medical_staff, require_staff
from app.core.db.databases import async_get_db
from app.core.exceptions import (
    DuplicateChartNumberError,
    InvalidImageExtensionError,
    MedicalRecordNotFoundError,
    PatientNotFoundError,
    UserNotFoundError,
    XrayImageNotFoundError,
)
from app.models.users import User
from app.schemas.ai_analysis_results import AIAnalysisResponse
from app.schemas.medical_records import MedicalRecordListItem, MedicalRecordResponse
from app.services import ai_analysis_results as ai_analysis_service
from app.services import medical_records as medical_record_service


router = APIRouter(prefix="/api/v1", tags=["Medical Records"])

# Stage 5 ⑤: 진료기록 등록은 의료인 전용(require_medical_staff), 나머지 4개는 STAFF·ADMIN(require_staff)

PATIENT_NOT_FOUND = "환자를 찾을 수 없습니다."
MEDICAL_RECORD_NOT_FOUND = "진료기록을 찾을 수 없습니다."
USER_NOT_FOUND = "회원을 찾을 수 없습니다."
CHART_NUMBER_ALREADY_USED = "이미 등록된 차트 넘버입니다."
INVALID_IMAGE_EXTENSION = "png, jpg, jpeg 이미지만 업로드할 수 있습니다."

XRAY_IMAGE_NOT_FOUND = "X-ray 이미지를 찾을 수 없습니다."


@router.post(
    "/medical-records",
    response_model=MedicalRecordResponse,
    status_code=status.HTTP_201_CREATED,
    summary="진료기록 등록",
)
async def create_medical_record(
    patient_id: int = Form(),
    chart_number: str = Form(min_length=1, max_length=50),
    symptoms: str = Form(min_length=1),
    xray_image: UploadFile = File(),
    # Stage 5 ⑤: 임시 Form 필드 uploader_id를 없애고 로그인한 사용자를 업로더로 저장
    # (프론트가 uploader_id를 보내도 선언하지 않은 Form 필드라 무시된다)
    current_user: User = Depends(require_medical_staff),
    db: AsyncSession = Depends(async_get_db),
):
    try:
        return await medical_record_service.create_medical_record(
            db,
            patient_id=patient_id,
            chart_number=chart_number,
            symptoms=symptoms,
            xray_image=xray_image,
            uploader_id=current_user.id,
        )
    except PatientNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, PATIENT_NOT_FOUND)
    except UserNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, USER_NOT_FOUND)
    except DuplicateChartNumberError:
        raise HTTPException(status.HTTP_409_CONFLICT, CHART_NUMBER_ALREADY_USED)
    except InvalidImageExtensionError:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, INVALID_IMAGE_EXTENSION)


@router.get(
    "/patients/{patient_id}/medical-records",
    response_model=list[MedicalRecordListItem],
    status_code=status.HTTP_200_OK,
    summary="환자별 진료기록 목록 조회",
    dependencies=[Depends(require_staff)],
)
async def get_patient_medical_records(
    patient_id: int,
    db: AsyncSession = Depends(async_get_db),
):
    try:
        return await medical_record_service.get_patient_medical_records(db, patient_id)
    except PatientNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, PATIENT_NOT_FOUND)


@router.get(
    "/medical-records/{record_id}",
    response_model=MedicalRecordResponse,
    status_code=status.HTTP_200_OK,
    summary="진료기록 상세 조회",
    dependencies=[Depends(require_staff)],
)
async def get_medical_record(record_id: int, db: AsyncSession = Depends(async_get_db)):
    try:
        return await medical_record_service.get_medical_record(db, record_id)
    except MedicalRecordNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, MEDICAL_RECORD_NOT_FOUND)


@router.post("/medical-records/{record_id}/predict", response_model=AIAnalysisResponse,
             status_code=status.HTTP_200_OK, summary="AI 폐렴 예측 실행",
             dependencies=[Depends(require_staff)])
async def predict_pneumonia(record_id: int, db: AsyncSession = Depends(async_get_db)):
    try:
        return await ai_analysis_service.predict(db, record_id)
    #   MedicalRecordNotFoundError → 404 MEDICAL_RECORD_NOT_FOUND
    except MedicalRecordNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, MEDICAL_RECORD_NOT_FOUND)
    #   XrayImageNotFoundError → 404 XRAY_IMAGE_NOT_FOUND
    except XrayImageNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, XRAY_IMAGE_NOT_FOUND)

@router.get("/medical-records/{record_id}/analyses", response_model=list[AIAnalysisResponse],
            status_code=status.HTTP_200_OK, summary="AI 예측 결과 목록 조회",
            dependencies=[Depends(require_staff)])
async def get_record_analyses(record_id: int, db: AsyncSession = Depends(async_get_db)):
    try:
        return await ai_analysis_service.list_by_record(db, record_id)
    except MedicalRecordNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, MEDICAL_RECORD_NOT_FOUND)
