# ----- Stage 5 로그인 ① (담당: 문지윤) -----
# 로그인한 사용자를 꺼내는 공통 의존성.
# 사용 예: current_user: User = Depends(get_current_user)
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db.databases import async_get_db
from app.core.exceptions import InvalidTokenError
from app.core.security import ACCESS_TOKEN_TYPE, decode_token
from app.models.users import Department, Role, User
from app.repositories import users as user_repository


INVALID_TOKEN = "인증 정보가 유효하지 않습니다."
FORBIDDEN = "권한이 없습니다."

# Authorization: Bearer <access token> 헤더에서 토큰을 꺼낸다.
# tokenUrl은 Swagger의 Authorize 버튼이 로그인할 주소다.
# auto_error=False: 토큰이 없을 때 FastAPI 기본 영어 메시지 대신 아래 한국어 401을 쓰기 위함
oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/v1/users/login",
    auto_error=False
)


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=INVALID_TOKEN,
        headers={"WWW-Authenticate": "Bearer"}
    )


async def get_current_user(
    token: str | None = Depends(oauth2_scheme),
    db: AsyncSession = Depends(async_get_db)
) -> User:

    # 1. 토큰 없음 → 401
    if not token:
        raise _unauthorized()

    # 2. 서명 오류·만료·refresh token 사용 → 401 (이유는 구분하지 않는다)
    try:
        user_id = decode_token(token, ACCESS_TOKEN_TYPE)
    except InvalidTokenError:
        raise _unauthorized() from None

    # 3. 회원이 없거나 탈퇴(비활성) → 401
    user = await user_repository.get_user_by_id(db, user_id)
    if user is None or not user.is_active:
        raise _unauthorized()

    # 4. 권한(role) 검사는 하지 않는다. 권한 부족(403)은 아래 require_roles가 맡는다
    return user


# ----- Stage 5 ④ 권한 검사 (담당: 문지윤) -----
# 로그인(401)을 먼저 확인한 뒤, 허용된 권한이 아니면 403을 준다.
# 사용 예: current_user: User = Depends(require_roles(Role.ADMIN))
# 401과 403을 섞지 않는다: 프론트는 401을 받으면 refresh 후 로그아웃시킨다
def require_roles(*roles: Role):

    async def check_role(
        current_user: User = Depends(get_current_user)
    ) -> User:
        if current_user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=FORBIDDEN
            )
        return current_user

    return check_role


# 관리자 전용 API에 쓰는 의존성 (④ 관리자 API, 기존 /users/{user_id})
require_admin = require_roles(Role.ADMIN)


# ----- Stage 5 ⑤ 환자·진료기록·AI 예측 권한 (담당: 문지윤) -----
# 승인된 전원(STAFF·ADMIN)용: 환자 목록·상세·수정·삭제, 진료기록 목록·상세, AI 예측 실행·결과 목록
# PENDING(승인 대기)은 403
require_staff = require_roles(Role.STAFF, Role.ADMIN)


# 의료인 전용: 환자 등록(REQ-PTNT-001), 진료기록 등록(REQ-MDR-001)
# "의료인" = 부서 MEDICAL인 STAFF. ADMIN은 부서와 관계없이 허용 (⑤ 결정 2·3)
async def require_medical_staff(
    current_user: User = Depends(get_current_user)
) -> User:
    if current_user.role == Role.ADMIN:
        return current_user
    if current_user.role == Role.STAFF and current_user.department == Department.MEDICAL:
        return current_user
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=FORBIDDEN
    )
