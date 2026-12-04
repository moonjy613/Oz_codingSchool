# Day05 회원 Repository: DB 조회와 ORM 객체 변경만 한다. (commit/rollback은 Service가 한다)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.users import User


# [임시] 신애님 담당 함수. 신애님 코드가 day05에 합쳐지면 이 함수는 지운다.
async def get_user_by_id(db: AsyncSession, user_id: int) -> User | None:
    result = await db.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()


# ----- 삭제 (담당: 지혜) -----
async def delete_user(db: AsyncSession, user: User) -> None:
    await db.delete(user)
    await db.flush()  # DB에 바로 보내서 FK 제약 위반을 여기서 확인한다 (commit은 아님)