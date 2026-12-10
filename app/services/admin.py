# ----- Stage 5 ④ 관리자 (담당: 문지윤) -----
# 관리자 회원 목록(REQ-USER-004)과 권한 변경(REQ-USER-005)
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import SelfRoleChangeError, UserNotFoundError
from app.models.users import Department, Role, User
from app.repositories import users as user_repository


# 관리자 회원 목록 Service
# 활성 회원만, 모든 권한(PENDING 포함), id 오름차순. 검색·필터는 기존 목록과 같은 조건
async def get_admin_users(
    db: AsyncSession,
    query: str | None = None,
    department: Department | None = None
) -> list[User]:

    return await user_repository.get_users(db, query, department)


# 권한 변경 Service
async def update_user_role(
    db: AsyncSession,
    current_user: User,
    user_id: int,
    new_role: Role
) -> User:

    # 1. 본인 권한은 바꿀 수 없다 (변경하는 사람은 항상 ADMIN으로 남아 관리자가 0명이 되지 않음)
    if user_id == current_user.id:
        raise SelfRoleChangeError()

    try:
        # 2. 대상이 없거나 예전에 Soft Delete된 회원이면 404
        user = await user_repository.get_user_by_id(db, user_id)
        if user is None or not user.is_active:
            raise UserNotFoundError()

        # 3. 같은 권한이면 저장하지 않고 그대로 반환 (200)
        if user.role == new_role:
            return user

        # 4. 권한 변경 후 확정. 대상의 다음 요청부터 바로 적용된다 (토큰에 role이 없음)
        updated_user = await user_repository.update_user(db, user, {"role": new_role})
        await db.commit()
        return updated_user

    except SQLAlchemyError:
        await db.rollback()
        raise
