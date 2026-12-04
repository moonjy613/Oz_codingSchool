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


# [임시] 신애님 담당 함수. 신애님 코드가 day05에 합쳐지면 이 함수는 지운다.
async def get_user_by_id(db: AsyncSession, user_id: int) -> User | None:
    result = await db.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()


# ----- 삭제 (담당: 지혜) : Soft Delete -----
async def deactivate_user(db: AsyncSession, user: User) -> None:
    user.is_active = False  # 행은 지우지 않고 "탈퇴" 표시만 한다
    await db.flush()        # DB에 변경 내용을 보낸다 (commit은 Service가 한다)
