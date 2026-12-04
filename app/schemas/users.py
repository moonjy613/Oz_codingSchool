from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.users import Gender, Department, Role


# 공통 회원 정보 응답 Schema
class UserResponse(BaseModel):
    id: int
    email: str | None
    name: str | None
    phone_number: str | None
    gender: Gender
    department: Department
    role: Role
    is_active: bool
    created_at: datetime
    updated_at: datetime | None

    model_config = ConfigDict(from_attributes=True)