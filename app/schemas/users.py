from datetime import datetime

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)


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

# PATCH 회원 정보 수정 요청 Schema
class UserUpdate(BaseModel):
    email: EmailStr | None = Field(
        default=None, max_length=255
    )

    name: str | None = Field(
        default=None, min_length=1, max_length=20
    )

    phone_number: str | None = Field(
        default=None, min_length=1, max_length=20
    )

    password: str | None = Field(
        default=None, min_length=8, max_length=128
    )

    gender: Gender | None = None

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def validate_update(self):
        if not self.model_fields_set:
            raise ValueError(
                "At least one field must be provided."
            )

        for field in self.model_fields_set:
            if getattr(self, field) is None:
                raise ValueError(
                    f"{field} cannot be null."
                )

        return self


# POST 회원 생성 요청 Schema
class UserCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr = Field(max_length=255)
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(min_length=1, max_length=20)
    phone_number: str = Field(max_length=20, pattern=r"^[0-9-]+$")
    gender: Gender
    department: Department

    @field_validator("password")
    @classmethod
    def password_not_blank(cls, value: str) -> str:
        if value.strip() == "":
            raise ValueError("비밀번호는 공백만으로 이루어질 수 없습니다.")
        return value