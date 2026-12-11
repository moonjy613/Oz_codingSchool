# ----- Stage 5 로그인 ① (담당: 문지윤) -----
# 주소는 템플릿 프론트(static/apis.js)가 호출하는 /api/v1/users/login, /api/v1/users/me에 맞췄다.
from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import INVALID_TOKEN, get_current_user
from app.core.config import settings
from app.core.db.databases import async_get_db
from app.core.exceptions import (
    DuplicatePhoneNumberError,
    InvalidCredentialsError,
    InvalidCurrentPasswordError,
    InvalidTokenError,
)
from app.core.security import create_access_token, create_refresh_token
from app.models.users import User
from app.schemas.auth import TokenResponse
from app.schemas.users import MyInfoUpdate, PasswordChange, UserResponse
from app.services import auth as auth_service
from app.services import me as me_service


router = APIRouter(
    prefix="/api/v1/users",
    tags=["Auth"]
)


INVALID_CREDENTIALS = "이메일 또는 비밀번호가 올바르지 않습니다."
PHONE_ALREADY_USED = "이미 사용 중인 휴대폰 번호입니다."  # 회원 API(users.py)와 같은 문구
INVALID_CURRENT_PASSWORD = "현재 비밀번호가 올바르지 않습니다."

REFRESH_COOKIE_NAME = "refresh_token"
# 쿠키는 /api/v1/users 아래 요청(refresh, logout)에만 전송된다
REFRESH_COOKIE_PATH = "/api/v1/users"


def _set_refresh_cookie(response: Response, user_id: int) -> None:
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=create_refresh_token(user_id),
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path=REFRESH_COOKIE_PATH,
        httponly=True,
        samesite="lax",
        secure=settings.REFRESH_COOKIE_SECURE
    )


def _delete_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        path=REFRESH_COOKIE_PATH,
        httponly=True,
        samesite="lax",
        secure=settings.REFRESH_COOKIE_SECURE
    )


# 로그인 API
# 요청: form 데이터 username(이메일), password (프론트 FormData, Swagger Authorize 모두 이 형식)
@router.post(
    "/login",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="로그인"
)
async def login(
    response: Response,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(async_get_db)
):
    # 1. 이메일·비밀번호 확인 (실패 이유는 구분하지 않고 같은 401)
    try:
        user = await auth_service.authenticate_user(
            db,
            form_data.username,
            form_data.password
        )

    except InvalidCredentialsError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=INVALID_CREDENTIALS,
            headers={"WWW-Authenticate": "Bearer"}
        )

    # 2. refresh token은 HttpOnly 쿠키로 (JavaScript에서 읽을 수 없음)
    _set_refresh_cookie(response, user.id)

    # 3. access token은 응답 본문으로
    return TokenResponse(access_token=create_access_token(user.id))


# 내 정보 조회 API (① 최소 범위: 조회만. 수정·비밀번호 변경·탈퇴는 ②)
@router.get(
    "/me",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="내 정보 조회"
)
async def read_me(
    current_user: User = Depends(get_current_user)
):
    return current_user


# ----- Stage 5 ② 내 정보 수정·비밀번호 변경·탈퇴 (담당: 문지윤) -----
# 모두 로그인한 본인만 다룬다 (주소에 user_id 없음)

# 내 정보 수정 API: 부서·휴대폰 (REQ-USER-007)
@router.patch(
    "/me",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="내 정보 수정"
)
async def update_me(
    data: MyInfoUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(async_get_db)
):
    try:
        return await me_service.update_my_info(db, current_user, data)

    except DuplicatePhoneNumberError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=PHONE_ALREADY_USED
        )


# 비밀번호 변경 API (REQ-USER-008)
@router.patch(
    "/me/password",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="비밀번호 변경"
)
async def change_my_password(
    data: PasswordChange,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(async_get_db)
):
    try:
        await me_service.change_my_password(db, current_user, data)

    except InvalidCurrentPasswordError:
        # 401이 아니라 400: 프론트는 401을 받으면 refresh 후 로그아웃시킨다
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=INVALID_CURRENT_PASSWORD
        )

    return Response(status_code=status.HTTP_204_NO_CONTENT)


# 탈퇴 API: 실제 삭제 (REQ-USER-009)
@router.delete(
    "/me",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="회원 탈퇴"
)
async def delete_me(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(async_get_db)
):
    await me_service.delete_me(db, current_user)

    # refresh token 쿠키도 지운다 (설정할 때와 같은 path여야 지워진다)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    _delete_refresh_cookie(response)
    return response


# ----- Stage 5 ③ 로그아웃·refresh (담당: 문지윤) -----
@router.post(
    "/refresh",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="토큰 갱신"
)
async def refresh(
    refresh_token: str | None = Cookie(default=None, alias="refresh_token", include_in_schema=False),
    db: AsyncSession = Depends(async_get_db)
):
    try:
        user = await auth_service.get_user_from_refresh_token(db, refresh_token)
    except InvalidTokenError:
        response = JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"detail": INVALID_TOKEN},
            headers={"WWW-Authenticate": "Bearer"}
        )
        _delete_refresh_cookie(response)
        return response

    return TokenResponse(access_token=create_access_token(user.id))


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="로그아웃"
)
async def logout():
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    _delete_refresh_cookie(response)
    return response
