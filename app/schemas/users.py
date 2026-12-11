from datetime import datetime
from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    model_validator,
)


from app.models.users import Gender, Department, Role


def password_not_blank(value: str) -> str:
    if not value.strip():
        raise ValueError("비밀번호는 공백만으로 이루어질 수 없습니다.")
    return value


Password = Annotated[str, Field(min_length=8, max_length=128), AfterValidator(password_not_blank)]
PhoneNumber = Annotated[str, Field(max_length=20, pattern=r"^[0-9-]+$")]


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

    phone_number: PhoneNumber | None = None

    password: Password | None = None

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
    password: Password
    name: str = Field(min_length=1, max_length=20)
    phone_number: PhoneNumber
    gender: Gender
    department: Department


# ----- Stage 5 ② 내 정보 (담당: 문지윤) -----
# PATCH /users/me 요청 Schema: 부서·휴대폰만 수정 가능 (REQ-USER-007)
class MyInfoUpdate(BaseModel):
    department: Department | None = None
    phone_number: PhoneNumber | None = None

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


# PATCH /users/me/password 요청 Schema (REQ-USER-008)
class PasswordChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # 현재 비밀번호는 저장된 해시와 비교만 한다 (규칙 검사 없음, 최대 길이만 제한)
    current_password: str = Field(min_length=1, max_length=128)
    # 새 비밀번호는 회원가입과 같은 규칙 (8~128자, 공백만 금지)
    new_password: Password


# ----- Stage 5 ④ 관리자 (담당: 문지윤) -----
# PATCH /admin/users/role 요청 Schema (REQ-USER-005)
# 프론트(static/apis.js adminUpdateUserRole)가 보내는 {user_id, new_role} 그대로
class RoleUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: int = Field(ge=1)
    new_role: Role
