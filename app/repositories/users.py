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


# 활성 여부와 관계없이 회원 ID로 조회
async def get_user_by_id(db: AsyncSession, user_id: int) -> User | None:
    result = await db.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()


# ----- 삭제 (담당: 지혜) -----
# Stage 5 ②-0 (MJY): Soft Delete(is_active=False)에서 실제 삭제로 변경 (REQ-USER-009)
# 이 회원이 올린 xray_images.uploader_id는 DB가 NULL로 바꾼다 (ON DELETE SET NULL)
async def delete_user(db: AsyncSession, user: User) -> None:
    await db.delete(user)  # users 행을 지운다
    await db.flush()       # DB에 변경 내용을 보낸다 (commit은 Service가 한다)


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

    # Stage 5 ④ (MJY): id 오름차순 고정 (관리자 화면에서 권한 변경 후 다시 불러와도 순서 유지)
    stmt = stmt.order_by(User.id)

    result = await db.execute(stmt)

    return list(result.scalars().all())
