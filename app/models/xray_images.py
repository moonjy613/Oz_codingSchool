
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Integer,
    String,
    DateTime,
    ForeignKey,
    func
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class XrayImage(Base):
    __tablename__ = "xray_images"

    # Primary Key
    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True
    )

    # Foreign Key - 진료 기록
    record_id: Mapped[int] = mapped_column(
    BigInteger().with_variant(Integer, "sqlite"),
    ForeignKey("medical_records.id"),
    nullable=False
    )

    # Foreign Key - 이미지 업로더
    uploader_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id"),
        nullable=False
    )

    # X-ray 이미지 URL
    image_url: Mapped[str] = mapped_column(
        String(2048),
        nullable=False
    )

    # X-ray 촬영 시간
    shooting_datetime: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False
    )

    # 데이터 생성 시간
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False
    )
