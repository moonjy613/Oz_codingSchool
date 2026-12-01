
# app/apis/practice_apis.py

import re

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field, field_validator


# ==========================================
# 1. 공통 Router
# ==========================================

router = APIRouter(
    prefix="/practice_api",
    tags=["Practice API"]
)


# ==========================================
# 2. 회원 데이터
# ==========================================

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

# 회원 삭제 후에도 기존 ID가 재사용되지 않도록 관리
next_user_id = max(user["id"] for user in user_list) + 1


# ==========================================
# 3. 검증용 정규표현식
# ==========================================

EMAIL_REGEX = re.compile(
    r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"
)

UPPERCASE_REGEX = re.compile(r"[A-Z]")
SPECIAL_CHAR_REGEX = re.compile(r"[^\w\s]|_")


# ==========================================
# 4. 공통 검증 함수
# ==========================================

def check_email(value):
    if not EMAIL_REGEX.fullmatch(value):
        raise ValueError("올바른 이메일 형식이 아닙니다.")

    return value


def check_password(value):
    if not UPPERCASE_REGEX.search(value):
        raise ValueError(
            "비밀번호에 대문자가 최소 1개 포함되어야 합니다."
        )

    if not SPECIAL_CHAR_REGEX.search(value):
        raise ValueError(
            "비밀번호에 특수문자가 최소 1개 포함되어야 합니다."
        )

    return value


# ==========================================
# 5. 회원 정보 응답 스키마
# ==========================================

class UserResponse(BaseModel):
    id: int
    name: str
    age: int
    email: str


# ==========================================
# 6. 신규 회원 추가 Request Body
# ==========================================

class UserCreateRequest(BaseModel):

    name: str = Field(..., min_length=2, max_length=10)
    age: int = Field(..., ge=14)
    email: str = Field(..., max_length=30)
    password: str = Field(..., min_length=8, max_length=20)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value):
        return check_email(value)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value):
        return check_password(value)


# ==========================================
# 7. 회원 정보 수정 Request Body
# ==========================================

class UserUpdateRequest(BaseModel):

    age: int | None = Field(default=None, ge=14)

    email: str | None = Field(
        default=None,
        max_length=30
    )

    password: str | None = Field(
        default=None,
        min_length=8,
        max_length=20
    )

    @field_validator("email")
    @classmethod
    def validate_email(cls, value):
        if value is not None:
            return check_email(value)

        return value

    @field_validator("password")
    @classmethod
    def validate_password(cls, value):
        if value is not None:
            return check_password(value)

        return value


# ==========================================
# API ① 전체 회원 목록 조회
# ==========================================

@router.get(
    "/users",
    response_model=list[UserResponse],
    summary="① 전체 회원 목록 조회"
)
def get_users():
    return user_list


# ==========================================
# API ② 개별 회원 상세 조회
# ==========================================

@router.get(
    "/users/{user_id}",
    response_model=UserResponse,
    summary="② 개별 회원 상세 조회"
)
def get_user(user_id: int):

    for user in user_list:
        if user["id"] == user_id:
            return user

    raise HTTPException(
        status_code=404,
        detail="해당 회원을 찾을 수 없습니다."
    )


# ==========================================
# API ③ 신규 회원 추가
# ==========================================

@router.post(
    "/users",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="③ 신규 회원 추가"
)
def create_user(request: UserCreateRequest):

    global next_user_id

    # 이메일 중복 검사
    for user in user_list:
        if user["email"].lower() == request.email.lower():
            raise HTTPException(
                status_code=409,
                detail="이미 사용 중인 이메일입니다."
            )

    # 신규 회원 생성
    new_user = {
        "id": next_user_id,
        **request.model_dump()
    }

    # 회원 목록에 추가
    user_list.append(new_user)

    # 다음 회원 ID 증가
    next_user_id += 1

    return new_user


# ==========================================
# API ④ 회원 정보 수정
# ==========================================

@router.patch(
    "/users/{user_id}",
    response_model=UserResponse,
    summary="④ 회원 정보 수정"
)
def update_user(
    user_id: int,
    request: UserUpdateRequest
):

    # 실제 입력된 값만 추출
    update_data = request.model_dump(
        exclude_unset=True,
        exclude_none=True
    )

    # 수정할 항목이 없는 경우
    if not update_data:
        raise HTTPException(
            status_code=400,
            detail="수정할 정보를 입력해주세요."
        )

    # 수정할 회원 검색
    for user in user_list:

        if user["id"] == user_id:

            # 이메일을 수정하는 경우 중복 검사
            if "email" in update_data:

                for other_user in user_list:

                    if (
                        other_user["id"] != user_id
                        and other_user["email"].lower()
                        == update_data["email"].lower()
                    ):
                        raise HTTPException(
                            status_code=409,
                            detail="이미 사용 중인 이메일입니다."
                        )

            # 입력된 항목만 수정
            user.update(update_data)

            return user

    raise HTTPException(
        status_code=404,
        detail="해당 회원을 찾을 수 없습니다."
    )


# ==========================================
# API ⑤ 개별 회원 삭제
# ==========================================

@router.delete(
    "/users/{user_id}",
    summary="⑤ 개별 회원 삭제"
)
def delete_user(user_id: int):

    for user in user_list:

        if user["id"] == user_id:

            user_list.remove(user)

            return {
                "message": "회원이 삭제되었습니다.",
                "user_id": user_id
            }

    raise HTTPException(
        status_code=404,
        detail="해당 회원을 찾을 수 없습니다."
    )
