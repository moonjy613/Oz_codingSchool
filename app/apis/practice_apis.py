from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, validator
from typing import Optional
import re

router = APIRouter(
    prefix="/practice_api",
    tags=["Practice API"]
)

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


# 회원 정보 수정 요청 데이터
class UserUpdate(BaseModel):
    age: Optional[int] = Field(default=None, ge=14)
    email: Optional[str] = None
    password: Optional[str] = None

    # 이메일 검증
    @validator("email")
    def validate_email(cls, value):
        if value is not None:
            if len(value) > 30:
                raise ValueError("이메일은 최대 30자까지 가능합니다.")

            if not re.fullmatch(
                r"^[\w.+-]+@[\w-]+(?:\.[\w-]+)+$",
                value
            ):
                raise ValueError("올바른 이메일 형식이 아닙니다.")

        return value

    # 비밀번호 검증
    @validator("password")
    def validate_password(cls, value):
        if value is not None:
            if not 8 <= len(value) <= 20:
                raise ValueError("비밀번호는 8~20자여야 합니다.")

            if not re.search(r"[A-Z]", value):
                raise ValueError("대문자를 포함해야 합니다.")

            if not re.search(r"[^A-Za-z0-9]", value):
                raise ValueError("특수문자를 포함해야 합니다.")

        return value


# 회원 정보 수정 API
@router.patch("/users/{user_id}")
def update_user(user_id: int, user_data: UserUpdate):

    # 1. 회원 ID 검색
    user = next(
        (u for u in user_list if u["id"] == user_id),
        None
    )

    # 2. 회원이 존재하지 않는 경우
    if user is None:
        raise HTTPException(
            status_code=404,
            detail="회원을 찾을 수 없습니다."
        )

    # 3. 입력받은 수정 항목 추출
    update_data = user_data.dict(exclude_unset=True)

    # 4. 수정할 항목이 없는 경우
    if not update_data:
        raise HTTPException(
            status_code=400,
            detail="수정할 정보를 입력해주세요."
        )

    # 5. 회원 정보 업데이트
    user.update(update_data)

    # 6. 비밀번호를 제외한 수정 결과 반환
    updated_user = {
        key: value
        for key, value in user.items()
        if key != "password"
    }

    return {
        "message": "회원 정보 수정 완료",
        "user": updated_user
    }



