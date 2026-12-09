# ----- Stage 5 로그인 ① (담당: 문지윤) -----
# 주소는 템플릿 프론트(static/apis.js)가 호출하는 /api/v1/users/login, /api/v1/users/me에 맞췄다.
from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_user
from app.core.config import settings
from app.core.db.databases import async_get_db
from app.core.exceptions import InvalidCredentialsError
from app.core.security import create_access_token, create_refresh_token
from app.models.users import User
from app.schemas.auth import TokenResponse
from app.schemas.users import UserResponse
from app.services import auth as auth_service


router = APIRouter(
    prefix="/api/v1/users",
    tags=["Auth"]
)


INVALID_CREDENTIALS = "이메일 또는 비밀번호가 올바르지 않습니다."

REFRESH_COOKIE_NAME = "refresh_token"
# 쿠키는 /api/v1/users 아래 요청(refresh, logout)에만 전송된다
REFRESH_COOKIE_PATH = "/api/v1/users"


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
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=create_refresh_token(user.id),
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
        path=REFRESH_COOKIE_PATH,
        httponly=True,
        samesite="lax",
        secure=settings.REFRESH_COOKIE_SECURE
    )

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
