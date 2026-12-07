from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import PatientNotFoundError
from app.models.patients import Patient
from app.repositories import patients as patient_repository
from app.schemas.patients import PatientCreate, PatientListQuery, PatientUpdate


async def create_patient(db: AsyncSession, data: PatientCreate) -> Patient:
    """등록 입력을 저장하고 커밋한 뒤 DB에서 갱신한 환자를 반환한다."""
    try:
        patient = await patient_repository.create_patient(db, data)
        await db.commit()
        await db.refresh(patient)
        return patient
    except Exception:
        await db.rollback()
        raise


async def update_patient(db: AsyncSession, patient_id: int, data: PatientUpdate) -> Patient:
    """환자 ID와 수정 입력을 받아 저장하고 커밋한 환자를 반환한다.

    해당 환자가 없으면 PatientNotFoundError를 발생시킨다.
    """
    try:
        patient = await patient_repository.get_patient_by_id(db, patient_id)
        if patient is None:
            raise PatientNotFoundError()

        await patient_repository.update_patient(db, patient, data)
        await db.commit()
        await db.refresh(patient)
        return patient
    except Exception:
        await db.rollback()
        raise


async def get_patients(db: AsyncSession, filters: PatientListQuery) -> list[Patient]:
    """검색 조건에 맞는 환자 목록을 반환하고, 일치하는 환자가 없으면 빈 목록을 반환한다."""
    return await patient_repository.get_patients(db, filters)


async def get_patient(db: AsyncSession, patient_id: int) -> Patient:
    """환자 ID로 조회해 반환하고, 없으면 PatientNotFoundError를 발생시킨다."""
    patient = await patient_repository.get_patient_by_id(db, patient_id)
    if patient is None:
        raise PatientNotFoundError()
    return patient


async def delete_patient(db: AsyncSession, patient_id: int) -> None:
    """환자와 연관 행을 삭제하고 DB 커밋이 성공한 뒤 이미지 파일을 삭제한다.

    해당 환자가 없으면 PatientNotFoundError를 발생시킨다.
    """
    # TODO [MJY] 환자 삭제를 구현해주세요
    raise NotImplementedError("TODO [MJY]")
