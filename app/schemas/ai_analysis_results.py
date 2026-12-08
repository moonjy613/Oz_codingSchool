from datetime import datetime

from pydantic import BaseModel, ConfigDict, field_validator


class AIAnalysisResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)   # ORM 객체를 model_validate로 바로 변환 가능

    id: int
    record_id: int
    is_pneumonia: bool
    confidence: float          # DB Numeric(5,2) → JSON 숫자(예: 94.8)
    heatmap_url: str | None    # DB의 "" → None
    ai_model: str
    created_at: datetime

    @field_validator("heatmap_url", mode="before")
    @classmethod
    def empty_heatmap_to_none(cls, value: str | None) -> str | None:
        return None if value == "" else value
