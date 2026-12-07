from sqlalchemy import select
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.medical_records import MedicalRecord
from app.models.patients import Patient
from app.schemas.patients import PatientCreate, PatientListQuery, PatientUpdate
from app.models.xray_images import XrayImage


async def get_patient_by_id(db: AsyncSession, patient_id: int) -> Patient | None:
    """환자 ID로 조회해 환자를 반환하고, 없으면 None을 반환한다."""
    result = await db.execute(select(Patient).where(Patient.id == patient_id))
    return result.scalar_one_or_none()


async def create_patient(db: AsyncSession, data: PatientCreate) -> Patient:
    """등록 입력의 phone_number를 모델의 phone으로 저장하고 환자를 반환한다."""
    patient = Patient(
        name=data.name,
        age=data.age,
        gender=data.gender,
        phone=data.phone_number,
    )
    db.add(patient)
    await db.flush()
    return patient


async def update_patient(
    db: AsyncSession,
    patient: Patient,
    data: PatientUpdate,
) -> Patient:
    """환자에 exclude_unset으로 추출한 입력 필드만 반영하고 반환한다.

    phone_number가 입력되면 모델의 phone에 반영한다.
    """
    updates = data.model_dump(exclude_unset=True)
    if "phone_number" in updates:
        updates["phone"] = updates.pop("phone_number")

    for field, value in updates.items():
        setattr(patient, field, value)

    await db.flush()
    return patient


async def get_patients(db: AsyncSession, filters: PatientListQuery) -> list[Patient]:
    """이름 부분 일치, 성별, 나이 범위를 AND로 적용해 ID 내림차순으로 반환한다."""
    stmt = select(Patient)

    if filters.name:
        stmt = stmt.where(Patient.name.contains(filters.name.strip()))
    if filters.gender is not None:
        stmt = stmt.where(Patient.gender == filters.gender)
    if filters.min_age is not None:
        stmt = stmt.where(Patient.age >= filters.min_age)
    if filters.max_age is not None:
        stmt = stmt.where(Patient.age <= filters.max_age)

    stmt = stmt.order_by(Patient.id.desc())
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def delete_patient_with_records(db: AsyncSession, patient_id: int) -> list[str]:
    """환자 ID에 해당하는 이미지 주소를 모아 반환하고 관련 행을 삭제한다.

    한 트랜잭션에서 xray_images, medical_records, patients 순서로 삭제한다.
    ai_analysis_results는 DB의 CASCADE로 삭제된다.
    """
        # 이 환자의 진료기록 id들 (아래 쿼리 안에서 조건으로만 쓰는 SELECT)
    record_ids = select(MedicalRecord.id).where(MedicalRecord.patient_id == patient_id)

    # 1. 지울 이미지 주소를 먼저 모아 둔다 (행을 지우면 주소를 알 수 없음)
    result = await db.execute(
        select(XrayImage.image_url).where(XrayImage.record_id.in_(record_ids))
    )
    image_urls = list(result.scalars().all())

    # 2. 손자 → 자식 → 부모 순서로 삭제 (ai_analysis_results는 DB CASCADE)
    await db.execute(delete(XrayImage).where(XrayImage.record_id.in_(record_ids)))
    await db.execute(delete(MedicalRecord).where(MedicalRecord.patient_id == patient_id))
    await db.execute(delete(Patient).where(Patient.id == patient_id))

    # commit은 Service가 한다
    return image_urls
