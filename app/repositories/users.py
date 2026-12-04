from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.users import Department, User


# 전화번호로 회원 조회
async def get_user_by_phone_number(
    db: AsyncSession,
    phone_number: str
) -> User | None:

    stmt = select(User).where(
        User.phone_number == phone_number
    )

    result = await db.execute(stmt)

    return result.scalar_one_or_none()


# 회원 정보 수정
async def update_user(
    db: AsyncSession,
    user: User,
    updates: dict
) -> User:

    for field, value in updates.items():
        setattr(user, field, value)

    await db.flush()
    await db.refresh(user)

    return user



# 활성 회원 목록 조회
async def get_users(
    db: AsyncSession,
    keyword: str | None = None,
    department: Department | None = None
) -> list[User]:

    stmt = select(User).where(User.is_active.is_(True))

    # 이름 또는 이메일 검색
    if keyword:
        search_term = f"%{keyword}%"

        stmt = stmt.where(
            or_(
                User.name.ilike(search_term),
                User.email.ilike(search_term)
            )
        )

    # 부서 필터
    if department is not None:
        stmt = stmt.where(User.department == department)

    result = await db.execute(stmt)

    return list(result.scalars().all())


# 회원 ID로 조회
async def get_user_by_id(db: AsyncSession, user_id: int) -> User | None:
    stmt = select(User).where(User.id == user_id)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()