# ----- Stage 5 로그인 ① (담당: 문지윤) -----
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import InvalidCredentialsError, InvalidTokenError
from app.core.security import REFRESH_TOKEN_TYPE, decode_token, hash_password, verify_password
from app.models.users import User
from app.repositories import users as user_repository


# 회원이 없을 때도 비밀번호 확인을 한 번 실행해서 응답 시간을 비슷하게 맞춘다.
# (응답 시간 차이로 가입된 이메일인지 추측하지 못하게 하기 위함)
_DUMMY_HASH = hash_password("dummy-password-for-timing")


# 로그인 Service: 이메일·비밀번호 확인
async def authenticate_user(
    db: AsyncSession,
    email: str,
    password: str
) -> User:

    # 1. 이메일로 회원 조회 (탈퇴 회원도 조회됨)
    user = await user_repository.get_user_by_email(db, email)

    # 2. 회원이 없거나 비밀번호 해시가 없으면 더미 확인 후 실패
    if user is None or user.hashed_password is None:
        verify_password(password, _DUMMY_HASH)
        raise InvalidCredentialsError()

    # 3. 비밀번호 확인 (탈퇴 회원도 먼저 확인해 응답 시간을 맞춘다)
    if not verify_password(password, user.hashed_password):
        raise InvalidCredentialsError()

    # 4. 탈퇴(비활성) 회원은 실패. 실패 이유는 구분하지 않는다.
    if not user.is_active:
        raise InvalidCredentialsError()

    # 5. PENDING(승인 대기) 회원도 로그인은 허용한다 (설계 결정 6)
    return user


# ----- Stage 5 ③ 로그아웃·refresh (담당: 문지윤) -----
async def get_user_from_refresh_token(db: AsyncSession, token: str | None) -> User:
    if not token:
        raise InvalidTokenError()

    user_id = decode_token(token, REFRESH_TOKEN_TYPE)
    user = await user_repository.get_user_by_id(db, user_id)
    if user is None or not user.is_active:
        raise InvalidTokenError()

    return user
