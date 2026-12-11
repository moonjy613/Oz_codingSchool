from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import require_admin
from app.core.db.databases import async_get_db
from app.models.users import Department
from app.schemas.users import UserCreate, UserUpdate, UserResponse
from app.services import users as user_service
from app.core.exceptions import (
    UserNotFoundError,
    DuplicateEmailError,
    DuplicatePhoneNumberError,
)


router = APIRouter(
    prefix="/api/v1/users",
    tags=["Users"]
)


USER_NOT_FOUND = "회원을 찾을 수 없습니다."
EMAIL_ALREADY_USED = "이미 사용 중인 이메일입니다."
PHONE_ALREADY_USED = "이미 사용 중인 휴대폰 번호입니다."

# Stage 5 ④ (MJY): /{user_id} 상세·수정·삭제는 관리자 전용 (토큰 없음 401, 관리자 아님 403)
# 목록(GET "")은 프론트 임시 로그인(setTempUser)이 토큰 없이 쓰므로 ⑥까지 공개, 회원가입(POST "")은 계속 공개
ADMIN_ONLY = [Depends(require_admin)]


# Day05 회원 CRUD API 구현 예정
# GET    ""           : 전체 회원 조회
# GET    "/{user_id}" : 개별 회원 조회
# POST   ""           : 신규 회원 생성
# PATCH  "/{user_id}" : 회원 정보 수정
# DELETE "/{user_id}" : 회원 삭제


# 회원 정보 수정 API
@router.patch(
    "/{user_id}",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="회원 정보 수정",
    dependencies=ADMIN_ONLY
)
async def update_user(
    user_id: int,
    data: UserUpdate,
    db: AsyncSession = Depends(async_get_db)
):
    try:
        return await user_service.update_user(
            db,
            user_id,
            data
        )

    except UserNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=USER_NOT_FOUND
        )

    except DuplicateEmailError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=EMAIL_ALREADY_USED
        )

    except DuplicatePhoneNumberError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=PHONE_ALREADY_USED
        )

    except IntegrityError as exc:
        if getattr(exc.orig, "args", ())[:1] == (1062,):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="이미 사용 중인 회원 정보입니다."
            ) from exc

        raise


# 회원 생성 API
@router.post(
    "",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="회원 생성"
)
async def create_user(
    data: UserCreate,
    db: AsyncSession = Depends(async_get_db)
):
    try:
        return await user_service.create_user(
            db,
            data
        )

    except DuplicateEmailError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=EMAIL_ALREADY_USED
        )

    except DuplicatePhoneNumberError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=PHONE_ALREADY_USED
        )


# ----- 삭제 (담당: 지혜) : Soft Delete -----
@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="회원 삭제 (비활성화)",
    dependencies=ADMIN_ONLY,
)
async def delete_user(user_id: int, db: AsyncSession = Depends(async_get_db)):
    try:
        await user_service.delete_user(db, user_id)
    except UserNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, USER_NOT_FOUND)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# 회원 목록 조회 API
# Stage 5 ⑥: 임시 로그인(setTempUser) 제거로 공개할 이유가 없어져 관리자 전용으로 변경
@router.get(
    "",
    response_model=list[UserResponse],
    status_code=status.HTTP_200_OK,
    summary="회원 목록 조회",
    dependencies=ADMIN_ONLY
)
async def get_users(
    keyword: str | None = Query(default=None, min_length=1),
    department: Department | None = None,
    db: AsyncSession = Depends(async_get_db)
):
    return await user_service.get_users(
        db,
        keyword,
        department
    )


# 개별 회원 조회 API
@router.get(
    "/{user_id}",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="회원 상세 조회",
    dependencies=ADMIN_ONLY
)
async def get_user(
    user_id: int,
    db: AsyncSession = Depends(async_get_db)
):
    try:
        return await user_service.get_user(db, user_id)

    except UserNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=USER_NOT_FOUND
        )
