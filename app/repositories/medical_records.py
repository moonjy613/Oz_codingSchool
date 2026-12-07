from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.medical_records import MedicalRecord
from app.models.xray_images import XrayImage 


async def get_medical_record_by_id(db: AsyncSession, record_id: int) -> MedicalRecord | None:
    """진료기록 ID로 조회해 진료기록을 반환하고, 없으면 None을 반환한다."""
    result = await db.execute(select(MedicalRecord).where(MedicalRecord.id == record_id))
    return result.scalar_one_or_none()


async def chart_number_exists(db: AsyncSession, chart_number: str) -> bool:
    """같은 차트 넘버로 등록된 진료기록이 있는지 반환한다."""
    result = await db.execute(
        select(MedicalRecord.id).where(MedicalRecord.chart_number == chart_number)
    )
    return result.scalar_one_or_none() is not None


async def create_medical_record_with_image(
    db: AsyncSession,
    patient_id: int,
    chart_number: str,
    symptoms: str,
    image_url: str,
    uploader_id: int,
    registered_at: datetime,
) -> MedicalRecord:
    """등록 입력으로 medical_records와 xray_images에 한 행씩 저장한다.

    이미지의 shooting_datetime은 registered_at을 사용하고 생성한 진료기록을 반환한다.
    """
    # 1. 진료기록 1행
    record = MedicalRecord(
        patient_id=patient_id,
        chart_number=chart_number,
        symptoms=symptoms,
    )
    db.add(record)
    await db.flush()    # INSERT를 보내서 record.id를 받는다 (아직 확정 아님)

    # 2. X-ray 이미지 정보 1행 (1번의 id를 사용)
    xray_image = XrayImage(
        record_id=record.id,
        uploader_id=uploader_id,
        image_url=image_url,
        shooting_datetime=registered_at, # 요구사항에 없는 값 -> 등록 시각 (설계 예외)
    )
    db.add(xray_image)
    await db.flush()

    # commit은 Service가 한다
    return record


async def get_medical_records_by_patient(
    db: AsyncSession,
    patient_id: int,
) -> list[MedicalRecord]:
    """환자 ID에 해당하는 진료기록 목록을 최근 등록 순으로 반환한다."""
    result = await db.execute(
        select(MedicalRecord)
        .where(MedicalRecord.patient_id == patient_id)
        .order_by(MedicalRecord.id.desc())
    )
    return list(result.scalars().all())


async def get_xray_image_url_by_record(db: AsyncSession, record_id: int) -> str | None:
    """진료기록 상세에 넣을 이미지 주소를 조회하고, 이미지가 없으면 None을 반환한다."""
    result = await db.execute(
        select(XrayImage.image_url)
        .where(XrayImage.record_id == record_id)
        .order_by(XrayImage.id)
        .limit(1)
    )
    return result.scalar_one_or_none()
