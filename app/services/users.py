# Day05 회원 Service: 업무 로직과 쓰기 트랜잭션(commit/rollback)을 담당한다.
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import UserDeletionConflictError, UserNotFoundError
from app.repositories import users as user_repository

MYSQL_FK_PARENT_ROW_ERROR = 1451  # "다른 표가 이 행을 참조하고 있어서 지울 수 없음"


# ----- 삭제 (담당: 지혜) -----
async def delete_user(db: AsyncSession, user_id: int) -> None:
    user = await user_repository.get_user_by_id(db, user_id)
    if user is None:
        raise UserNotFoundError

    try:
        await user_repository.delete_user(db, user)
        await db.commit()
    except IntegrityError as error:
        await db.rollback()  # 실패한 삭제를 취소해서 DB를 원래대로 되돌린다
        error_code = error.orig.args[0] if error.orig and error.orig.args else None
        if error_code == MYSQL_FK_PARENT_ROW_ERROR:
            raise UserDeletionConflictError from error  # 확인된 FK 충돌만 409
        raise  # 그 밖의 제약 오류는 그대로 올려 보낸다 (500)