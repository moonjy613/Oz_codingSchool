from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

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

PATIENT_NOT_FOUND = "환자를 찾을 수 없습니다."


@router.post(
    "",
    response_model=PatientResponse,
    status_code=status.HTTP_201_CREATED,
    summary="환자 등록",
)
async def create_patient(data: PatientCreate, db: AsyncSession = Depends(async_get_db)):
    # TODO [JSA] 서비스의 create_patient를 호출해 결과를 돌려주세요
    raise NotImplementedError("TODO [JSA]")


@router.get(
    "",
    response_model=list[PatientResponse],
    status_code=status.HTTP_200_OK,
    summary="환자 목록 조회",
)
async def get_patients(
    filters: Annotated[PatientListQuery, Query()],
    db: AsyncSession = Depends(async_get_db),
):
    # TODO [KJH] 서비스의 get_patients를 호출해 결과를 돌려주세요
    raise NotImplementedError("TODO [KJH]")


@router.get(
    "/{patient_id}",
    response_model=PatientDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="환자 상세 조회",
)
async def get_patient(patient_id: int, db: AsyncSession = Depends(async_get_db)):
    try:
        # TODO [KJH] 서비스의 get_patient를 호출해 결과를 돌려주세요
        raise NotImplementedError("TODO [KJH]")
    except PatientNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, PATIENT_NOT_FOUND)


@router.patch(
    "/{patient_id}",
    response_model=PatientResponse,
    status_code=status.HTTP_200_OK,
    summary="환자 정보 수정",
)
async def update_patient(
    patient_id: int,
    data: PatientUpdate,
    db: AsyncSession = Depends(async_get_db),
):
    try:
        # TODO [JSA] 서비스의 update_patient를 호출해 결과를 돌려주세요
        raise NotImplementedError("TODO [JSA]")
    except PatientNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, PATIENT_NOT_FOUND)


@router.delete(
    "/{patient_id}",
    response_model=None,
    status_code=status.HTTP_204_NO_CONTENT,
    summary="환자 삭제",
)
async def delete_patient(patient_id: int, db: AsyncSession = Depends(async_get_db)):
    try:
        # TODO [MJY] 서비스의 delete_patient를 호출해주세요
        raise NotImplementedError("TODO [MJY]")
    except PatientNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, PATIENT_NOT_FOUND)

    return Response(status_code=status.HTTP_204_NO_CONTENT)
