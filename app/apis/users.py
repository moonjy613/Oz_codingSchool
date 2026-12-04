from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db.databases import async_get_db
from app.core.exceptions import UserDeletionConflictError, UserNotFoundError
from app.services import users as user_service

router = APIRouter(
    prefix="/api/v1/users",
    tags=["Users"]
)

# Day05 회원 CRUD API 구현 예정
# GET    ""           : 전체 회원 조회
# GET    "/{user_id}" : 개별 회원 조회
# POST   ""           : 신규 회원 생성
# PATCH  "/{user_id}" : 회원 정보 수정
# DELETE "/{user_id}" : 회원 삭제


# ----- 삭제 (담당: 지혜) -----
@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="회원 삭제",
)
async def delete_user(user_id: int, db: AsyncSession = Depends(async_get_db)):
    try:
        await user_service.delete_user(db, user_id)
    except UserNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "회원을 찾을 수 없습니다.")
    except UserDeletionConflictError:
        raise HTTPException(status.HTTP_409_CONFLICT, "연관된 X-ray 이미지가 있어 회원을 삭제할 수 없습니다.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)