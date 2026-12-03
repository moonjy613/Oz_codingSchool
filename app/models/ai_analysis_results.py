from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Integer,
    Boolean,
    Numeric,
    String,
    DateTime,
    ForeignKey,
    func
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

class AIAnalysisResult(Base):
    """AI 폐렴 예측 결과 모델"""

    __tablename__ = "ai_analysis_results"

    # AI 분석 결과 고유 ID (PK, 자동증가)
    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True
    )

    # 진료 기록 ID
    record_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        ForeignKey("medical_records.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    # 폐렴 진단 여부
    is_pneumonia: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False
    )

    # AI 예측 신뢰도 
    confidence: Mapped[Decimal] = mapped_column(
        Numeric(5, 2),
        nullable=False
    )

    # AI가 판별한 병변 표시 이미지 url
    heatmap_url: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    # AI 예측에 사용된 모델명 혹은 모델파일
    ai_model: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )

    # AI 폐렴 예측 결과 생성일시
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp()
    )

    # 수정 일시
    updated_at: Mapped[datetime|None] = mapped_column(
        DateTime,
        nullable=True,
        onupdate=func.current_timestamp()
    )