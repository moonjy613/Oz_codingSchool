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
    # TODO [MJY] 차트 넘버 중복 확인을 구현해주세요
    raise NotImplementedError("TODO [MJY]")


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
    # TODO [MJY] 진료기록과 이미지 정보 저장을 구현해주세요
    raise NotImplementedError("TODO [MJY]")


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
