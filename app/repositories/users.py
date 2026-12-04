from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.users import User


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

# 이메일로 회원 조회
async def get_user_by_email(
    db: AsyncSession,
    email: str
) -> User | None:

    stmt = select(User).where(
        User.email == email
    )

    result = await db.execute(stmt)

    return result.scalar_one_or_none()


# 회원 생성
async def create_user(
    db: AsyncSession,
    user: User
) -> User:

    db.add(user)
    await db.flush()

    return user