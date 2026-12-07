from datetime import datetime
from typing import Annotated

from pydantic import (
    AliasChoices,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from app.models.patients import Gender


PatientName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)]
PatientAge = Annotated[int, Field(ge=0, le=150)]
PhoneNumber = Annotated[str, Field(pattern=r"^[0-9]{10,11}$")]


class PatientCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: PatientName
    age: PatientAge
    gender: Gender
    phone_number: PhoneNumber


class PatientUpdate(BaseModel):
    name: PatientName | None = None
    phone_number: PhoneNumber | None = None

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def validate_update(self):
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided.")

        for field in self.model_fields_set:
            if getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null.")

        return self


class PatientDetailResponse(BaseModel):
    id: int
    name: str
    age: int
    gender: Gender | None
    phone_number: str = Field(validation_alias=AliasChoices("phone_number", "phone"))

    model_config = ConfigDict(from_attributes=True)


class PatientResponse(PatientDetailResponse):
    created_at: datetime
    updated_at: datetime | None


class PatientListQuery(BaseModel):
    name: str | None = None
    gender: Gender | None = None
    min_age: PatientAge | None = None
    max_age: PatientAge | None = None

    @model_validator(mode="after")
    def validate_age_range(self):
        if self.min_age is not None and self.max_age is not None and self.min_age > self.max_age:
            raise ValueError("min_age cannot be greater than max_age.")

        return self
