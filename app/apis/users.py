from fastapi import APIRouter

router = APIRouter(
    prefix="/api/v1/users",
    tags=["Users"]
)

# Day05 회원 CRUD API 구현 예정
# GET    ""           : 전체 회원 조회
# GET    "/{user_id}" : 개별 회원 조회
# POST   ""           : 신규 회원 생성
# PATCH  "/{user_id}" : 회원 정보 수정
# DELETE "/{user_id}" : 회원 삭제

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db.databases import async_get_db
from app.schemas.users import UserUpdate, UserResponse
from app.models.users import Department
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
    summary="회원 정보 수정"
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
            detail="User not found."
        )

    except DuplicateEmailError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already exists."
        )

    except DuplicatePhoneNumberError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Phone number already exists."
        )

    except IntegrityError as exc:
        if getattr(exc.orig, "args", ())[:1] == (1062,):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Duplicate user information."
            ) from exc

        raise


# 회원 목록 조회 API
@router.get(
    "",
    response_model=list[UserResponse],
    status_code=status.HTTP_200_OK,
    summary="회원 목록 조회"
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
    summary="회원 상세 조회"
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
            detail="User not found."
        )