# Day05 회원 Service: 업무 로직과 쓰기 트랜잭션(commit/rollback)을 담당한다.
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import UserNotFoundError
from app.repositories import users as user_repository


# ----- 삭제 (담당: 지혜) : Soft Delete -----
async def delete_user(db: AsyncSession, user_id: int) -> None:
    user = await user_repository.get_user_by_id(db, user_id)
    if user is None or not user.is_active:
        raise UserNotFoundError  # 없는 회원 + 이미 탈퇴한 회원 → 404

    try:
        await user_repository.deactivate_user(db, user)
        await db.commit()
    except SQLAlchemyError:
        await db.rollback()  # 실패하면 DB를 원래대로 되돌린다
        raise                # 오류는 그대로 올려 보낸다 (500)