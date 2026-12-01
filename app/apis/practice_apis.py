# app/apis/practice_apis.py
import re

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field, field_validator

router = APIRouter(prefix="/practice_api", tags=["Practice API"])

user_list = [
	{
		"id": 1,
		"name": "홍길동",
		"age": 24,
		"email": "gildong24@example.com",
		"password": "Password1234!!"
	},
	{
		"id": 2,
		"name": "장문복",
		"age": 21,
		"email": "moonluck12@example.com",
		"password": "Check1321!"
	},
	{
		"id": 3,
		"name": "임우진",
		"age": 31,
		"email": "limousine33@example.com",
		"password": "lwsPAssword12@"
	}
]


# create-user
# 검증용 정규표현식
EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
UPPERCASE_REGEX = re.compile(r"[A-Z]")
LOWERCASE_REGEX = re.compile(r"[a-z]")
SPECIAL_CHAR_REGEX = re.compile(r"[^\w\s]|_")


class UserCreateRequest(BaseModel):
    """신규 회원 추가 Request Body"""

    name: str = Field(..., min_length=2, max_length=10)
    age: int = Field(..., ge=14)
    email: str = Field(..., max_length=30)
    password: str = Field(..., min_length=8, max_length=20)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        if not EMAIL_REGEX.fullmatch(value):
            raise ValueError("올바른 이메일 형식이 아닙니다.")
        return value

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        if not UPPERCASE_REGEX.search(value):
            raise ValueError("비밀번호에 대문자가 최소 1개 포함되어야 합니다.")
        if not LOWERCASE_REGEX.search(value):
            raise ValueError("비밀번호에 소문자가 최소 1개 포함되어야 합니다.")
        if not SPECIAL_CHAR_REGEX.search(value):
            raise ValueError("비밀번호에 특수문자가 최소 1개 포함되어야 합니다.")
        return value


class UserResponse(BaseModel):
    """회원 정보 응답 (비밀번호 제외)"""

    id: int
    name: str
    age: int
    email: str


@router.post("/users", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(request: UserCreateRequest):
    # 이메일 중복 검사
    if any(
        user["email"].lower() == request.email.lower()
        for user in user_list
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="이미 사용 중인 이메일입니다.",
        )

    # id 자동 증가 (현재 최대 id + 1)
    new_id = max((user["id"] for user in user_list), default=0) + 1

    new_user = {"id": new_id, **request.model_dump()}
    user_list.append(new_user)

    return new_user  # response_model 때문에 password는 응답에서 빠짐