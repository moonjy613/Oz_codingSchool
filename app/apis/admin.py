# ----- Stage 5 ④ 관리자 (담당: 문지윤) -----
# 주소는 템플릿 프론트(static/apis.js adminGetUsers, adminUpdateUserRole)가 호출하는
# /api/v1/admin/users, /api/v1/admin/users/role에 맞췄다.
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import require_admin
from app.core.db.databases import async_get_db
from app.core.exceptions import SelfRoleChangeError, UserNotFoundError
from app.models.users import Department, User
from app.schemas.users import RoleUpdate, UserResponse
from app.services import admin as admin_service


router = APIRouter(
    prefix="/api/v1/admin",
    tags=["Admin"]
)


USER_NOT_FOUND = "회원을 찾을 수 없습니다."  # 회원 API(users.py)와 같은 문구
SELF_ROLE_CHANGE = "본인의 권한은 변경할 수 없습니다."


# 관리자 회원 목록 API (REQ-USER-004)
# 검색어 이름은 프론트에 맞춰 query (기존 GET /users는 keyword)
@router.get(
    "/users",
    response_model=list[UserResponse],
    status_code=status.HTTP_200_OK,
    summary="관리자 회원 목록 조회"
)
async def get_admin_users(
    query: str | None = Query(default=None, min_length=1),
    department: Department | None = None,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(async_get_db)
):
    return await admin_service.get_admin_users(db, query, department)


# 권한 변경 API (REQ-USER-005)
@router.patch(
    "/users/role",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="회원 권한 변경"
)
async def update_user_role(
    data: RoleUpdate,
    current_user: User = Depends(require_admin),
    db: AsyncSession = Depends(async_get_db)
):
    try:
        return await admin_service.update_user_role(
            db,
            current_user,
            data.user_id,
            data.new_role
        )

    except SelfRoleChangeError:
        # 403이 아니라 400: 403은 "관리자가 아님"에만 쓴다
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=SELF_ROLE_CHANGE
        )

    except UserNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=USER_NOT_FOUND
        )
