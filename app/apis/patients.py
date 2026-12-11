from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import require_medical_staff, require_staff
from app.core.db.databases import async_get_db
from app.core.exceptions import PatientNotFoundError
from app.schemas.patients import (
    PatientCreate,
    PatientDetailResponse,
    PatientListQuery,
    PatientResponse,
    PatientUpdate,
)
from app.services import patients as patient_service


router = APIRouter(prefix="/api/v1/patients", tags=["Patients"])

# Stage 5 ⑤: 환자 등록은 의료인 전용(require_medical_staff), 나머지 4개는 STAFF·ADMIN(require_staff)

PATIENT_NOT_FOUND = "환자를 찾을 수 없습니다."


@router.post(
    "",
    response_model=PatientResponse,
    status_code=status.HTTP_201_CREATED,
    summary="환자 등록",
    dependencies=[Depends(require_medical_staff)],
)
async def create_patient(data: PatientCreate, db: AsyncSession = Depends(async_get_db)):
    return await patient_service.create_patient(db, data)


@router.get(
    "",
    response_model=list[PatientResponse],
    status_code=status.HTTP_200_OK,
    summary="환자 목록 조회",
    dependencies=[Depends(require_staff)],
)
async def get_patients(
    filters: Annotated[PatientListQuery, Query()],
    db: AsyncSession = Depends(async_get_db),
):
    return await patient_service.get_patients(db, filters)

@router.get(
    "/{patient_id}",
    response_model=PatientDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="환자 상세 조회",
    dependencies=[Depends(require_staff)],
)
async def get_patient(patient_id: int, db: AsyncSession = Depends(async_get_db)):
    try:
        return await patient_service.get_patient(db, patient_id)
    except PatientNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, PATIENT_NOT_FOUND)


@router.patch(
    "/{patient_id}",
    response_model=PatientResponse,
    status_code=status.HTTP_200_OK,
    summary="환자 정보 수정",
    dependencies=[Depends(require_staff)],
)
async def update_patient(
    patient_id: int,
    data: PatientUpdate,
    db: AsyncSession = Depends(async_get_db),
):
    try:
        return await patient_service.update_patient(db, patient_id, data)
    except PatientNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, PATIENT_NOT_FOUND)


@router.delete(
    "/{patient_id}",
    response_model=None,
    status_code=status.HTTP_204_NO_CONTENT,
    summary="환자 삭제",
    dependencies=[Depends(require_staff)],
)
async def delete_patient(patient_id: int, db: AsyncSession = Depends(async_get_db)):
    try:
        await patient_service.delete_patient(db, patient_id)
    except PatientNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, PATIENT_NOT_FOUND)

    return Response(status_code=status.HTTP_204_NO_CONTENT)
