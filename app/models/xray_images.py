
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
    # Stage 5 ②-0: 회원이 삭제(탈퇴)되면 NULL로 바뀐다 (ON DELETE SET NULL, revision 7c3e1a9d5b20)
    # 공식 ERD는 NOT NULL이지만 REQ-USER-009(탈퇴 시 즉시 삭제)와 환자 자료 보존을 위해 바꾼 설계 예외
    uploader_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey(
            "users.id",
            ondelete="SET NULL",
            name="fk_xray_images_uploader_id_users"
        ),
        nullable=True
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
