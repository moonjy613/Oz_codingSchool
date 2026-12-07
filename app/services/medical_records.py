from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    DuplicateChartNumberError,
    InvalidImageExtensionError,
    MedicalRecordNotFoundError,
    PatientNotFoundError,
    UserNotFoundError,
)
from app.core.files import delete_xray_images, save_xray_image
from app.repositories import medical_records as medical_record_repository
from app.repositories import patients as patient_repository
from app.repositories import users as user_repository
from app.schemas.medical_records import MedicalRecordListItem, MedicalRecordResponse


async def create_medical_record(
    db: AsyncSession,
    patient_id: int,
    chart_number: str,
    symptoms: str,
    xray_image: UploadFile,
    uploader_id: int,
) -> MedicalRecordResponse:
    """등록 입력과 업로드 파일을 받아 저장한 진료기록 응답을 반환한다.

    환자, 활성 업로더, 차트 중복, 파일 확장자를 순서대로 확인한 다음
    파일을 저장하고 DB에 저장 및 커밋한다. DB 저장이나 커밋에 실패하면
    트랜잭션을 롤백하고 저장한 파일을 삭제한다.

    확인에 실패하면 순서에 따라 PatientNotFoundError, UserNotFoundError,
    DuplicateChartNumberError, InvalidImageExtensionError를 발생시킨다.
    """
    # TODO [MJY] 진료기록 등록을 구현해주세요
    raise NotImplementedError("TODO [MJY]")


async def get_patient_medical_records(
    db: AsyncSession,
    patient_id: int,
) -> list[MedicalRecordListItem]:
    """환자 ID에 해당하는 진료기록 목록 응답을 최근 순으로 반환한다.

    목록의 증상은 shorten_symptoms로 줄인다. 환자가 없으면
    PatientNotFoundError를 발생시킨다.
    """
    # TODO [KJS] 환자별 진료기록 목록 응답을 구현해주세요
    raise NotImplementedError("TODO [KJS]")


async def get_medical_record(db: AsyncSession, record_id: int) -> MedicalRecordResponse:
    """진료기록 ID로 조회해 이미지 주소와 전체 증상을 포함한 상세 응답을 반환한다.

    진료기록이 없으면 MedicalRecordNotFoundError를 발생시킨다.
    """
    # TODO [KJS] 진료기록 상세 응답을 구현해주세요
    raise NotImplementedError("TODO [KJS]")


def shorten_symptoms(symptoms: str) -> str:
    """증상이 100자를 초과하면 앞 100자와 '...'을 반환하고, 그 외에는 그대로 반환한다."""
    # TODO [KJS] 목록용 증상 요약을 구현해주세요
    raise NotImplementedError("TODO [KJS]")
