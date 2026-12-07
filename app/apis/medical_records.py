from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db.databases import async_get_db
from app.core.exceptions import (
    DuplicateChartNumberError,
    InvalidImageExtensionError,
    MedicalRecordNotFoundError,
    PatientNotFoundError,
    UserNotFoundError,
)
from app.schemas.medical_records import MedicalRecordListItem, MedicalRecordResponse
from app.services import medical_records as medical_record_service


router = APIRouter(prefix="/api/v1", tags=["Medical Records"])

PATIENT_NOT_FOUND = "환자를 찾을 수 없습니다."
MEDICAL_RECORD_NOT_FOUND = "진료기록을 찾을 수 없습니다."
USER_NOT_FOUND = "회원을 찾을 수 없습니다."
CHART_NUMBER_ALREADY_USED = "이미 등록된 차트 넘버입니다."
INVALID_IMAGE_EXTENSION = "png, jpg, jpeg 이미지만 업로드할 수 있습니다."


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
    # 로그인 구현 전 임시 필드. 프론트(static/pages.js handleRecordCreate)는 아직 보내지 않음.
    # 로그인 구현 시 토큰 사용자로 교체
    uploader_id: int = Form(
        description=(
            "로그인 구현 전 임시 필드. 프론트(static/pages.js handleRecordCreate)는 아직 보내지 않음. "
            "로그인 구현 시 토큰 사용자로 교체"
        ),
    ),
    db: AsyncSession = Depends(async_get_db),
):
    try:
                return await medical_record_service.create_medical_record(
            db,
            patient_id=patient_id,
            chart_number=chart_number,
            symptoms=symptoms,
            xray_image=xray_image,
            uploader_id=uploader_id,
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
)
async def get_patient_medical_records(
    patient_id: int,
    db: AsyncSession = Depends(async_get_db),
):
    try:
        # TODO [KJS] 서비스의 get_patient_medical_records를 호출해 결과를 돌려주세요
        raise NotImplementedError("TODO [KJS]")
    except PatientNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, PATIENT_NOT_FOUND)


@router.get(
    "/medical-records/{record_id}",
    response_model=MedicalRecordResponse,
    status_code=status.HTTP_200_OK,
    summary="진료기록 상세 조회",
)
async def get_medical_record(record_id: int, db: AsyncSession = Depends(async_get_db)):
    try:
        # TODO [KJS] 서비스의 get_medical_record를 호출해 결과를 돌려주세요
        raise NotImplementedError("TODO [KJS]")
    except MedicalRecordNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, MEDICAL_RECORD_NOT_FOUND)
