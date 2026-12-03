from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Integer,
    String,
    Text,
    DateTime,
    ForeignKey,
    func
)

from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base

class MedicalRecord(Base):
    __tablename__ = "medical_records"
    
    id: Mapped[int] = mapped_column(
    BigInteger().with_variant(Integer, "sqlite"),
    primary_key=True,
    autoincrement=True
)
    patient_id: Mapped[int] = mapped_column(
    BigInteger().with_variant(Integer, "sqlite"),
    ForeignKey("patients.id"),
    nullable=False
)
    chart_number: Mapped[str] = mapped_column(
    String(50),
    unique=True,
    nullable=False
)
    symptoms: Mapped[str] = mapped_column(
    Text,
    nullable=False
)
    created_at: Mapped[datetime] = mapped_column(
    DateTime,
    server_default=func.now(),
    nullable=False
)
    updated_at: Mapped[datetime | None] = mapped_column(
    DateTime,
    onupdate=func.now(),
    nullable=True
)
    