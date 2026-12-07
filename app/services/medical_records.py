from datetime import datetime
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
        # ① 환자 확인
    patient = await patient_repository.get_patient_by_id(db, patient_id)
    if patient is None:
        raise PatientNotFoundError()

    # ② 업로더 확인 (Day05 정책: 탈퇴 회원은 없는 회원으로 취급)
    uploader = await user_repository.get_user_by_id(db, uploader_id)
    if uploader is None or not uploader.is_active:
        raise UserNotFoundError()

    # ③ 차트 넘버 중복 확인 (앞뒤 공백 제거 후)
    chart_number = chart_number.strip()
    if await medical_record_repository.chart_number_exists(db, chart_number):
        raise DuplicateChartNumberError()

    # ④ 파일 저장 (확장자가 틀리면 여기서 InvalidImageExtensionError, 파일은 안 생김)
    image_url = await save_xray_image(xray_image)

    # ⑤ DB 저장 + 확정. 실패하면 DB도 파일도 되돌린다
    try:
        record = await medical_record_repository.create_medical_record_with_image(
            db,
            patient_id=patient_id,
            chart_number=chart_number,
            symptoms=symptoms.strip(),
            image_url=image_url,
            uploader_id=uploader_id,
            registered_at=datetime.now(),
        )
        await db.commit()
    except Exception:
        await db.rollback()
        delete_xray_images([image_url])
        raise

    # DB가 만든 created_at 읽어 오기
    await db.refresh(record)

    return MedicalRecordResponse(
        id=record.id,
        patient_id=record.patient_id,
        chart_number=record.chart_number,
        symptoms=record.symptoms,
        xray_image_url=image_url,
        created_at=record.created_at,
    )


async def get_patient_medical_records(
    db: AsyncSession,
    patient_id: int,
) -> list[MedicalRecordListItem]:
    """환자 ID에 해당하는 진료기록 목록 응답을 최근 순으로 반환한다.

    목록의 증상은 shorten_symptoms로 줄인다. 환자가 없으면
    PatientNotFoundError를 발생시킨다.
    """
    patient = await patient_repository.get_patient_by_id(db, patient_id)
    if patient is None:
        raise PatientNotFoundError()

    records = await medical_record_repository.get_medical_records_by_patient(db, patient_id)
    items = []
    for record in records:
        items.append(
            MedicalRecordListItem(
                id=record.id,
                chart_number=record.chart_number,
                symptoms=shorten_symptoms(record.symptoms),
                created_at=record.created_at,
            )
        )
    return items


async def get_medical_record(db: AsyncSession, record_id: int) -> MedicalRecordResponse:
    """진료기록 ID로 조회해 이미지 주소와 전체 증상을 포함한 상세 응답을 반환한다.

    진료기록이 없으면 MedicalRecordNotFoundError를 발생시킨다.
    """
    record = await medical_record_repository.get_medical_record_by_id(db, record_id)
    if record is None:
        raise MedicalRecordNotFoundError()

    image_url = await medical_record_repository.get_xray_image_url_by_record(db, record_id)
    return MedicalRecordResponse(
        id=record.id,
        patient_id=record.patient_id,
        chart_number=record.chart_number,
        symptoms=record.symptoms,
        xray_image_url=image_url,
        created_at=record.created_at,
    )


def shorten_symptoms(symptoms: str) -> str:
    """증상이 100자를 초과하면 앞 100자와 '...'을 반환하고, 그 외에는 그대로 반환한다."""
    if len(symptoms) > 100:
        return symptoms[:100] + "..."
    return symptoms
