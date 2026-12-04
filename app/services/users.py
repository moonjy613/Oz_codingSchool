from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.users import User
from app.schemas.users import UserUpdate
from app.repositories import users as user_repository
from app.core.security import hash_password
from app.core.exceptions import (
    UserNotFoundError,
    DuplicateEmailError,
    DuplicatePhoneNumberError,
)


# 회원 정보 수정 Service
async def update_user(
    db: AsyncSession,
    user_id: int,
    data: UserUpdate
) -> User:

    try:
        # 1. 기존 회원 조회
        user = await db.get(User, user_id)

        if user is None:
            raise UserNotFoundError()

        # 2. 실제 입력된 수정 항목만 추출
        updates = data.model_dump(exclude_unset=True)

        # 3. 이메일 중복 확인
        if "email" in updates:
            stmt = select(User).where(
                User.email == updates["email"],
                User.id != user_id
            )

            result = await db.execute(stmt)

            if result.scalar_one_or_none() is not None:
                raise DuplicateEmailError()

        # 4. 전화번호 중복 확인
        if "phone_number" in updates:
            existing_user = (
                await user_repository.get_user_by_phone_number(
                    db,
                    updates["phone_number"]
                )
            )

            if (
                existing_user is not None
                and existing_user.id != user_id
            ):
                raise DuplicatePhoneNumberError()

        # 5. 비밀번호 해싱
        if "password" in updates:
            updates["hashed_password"] = hash_password(
                updates.pop("password")
            )

        # 6. Repository를 통한 회원 정보 수정
        updated_user = await user_repository.update_user(
            db,
            user,
            updates
        )

        # 7. 변경사항 확정
        await db.commit()

        return updated_user

    except IntegrityError:
        await db.rollback()
        raise

    except Exception:
        await db.rollback()
        raise


# ----- 삭제 (담당: 지혜) : Soft Delete -----
async def delete_user(db: AsyncSession, user_id: int) -> None:
    try:
        user = await user_repository.get_user_by_id(db, user_id)
        if user is None or not user.is_active:
            raise UserNotFoundError  # 없는 회원 + 이미 탈퇴한 회원 → 404

        await user_repository.deactivate_user(db, user)
        await db.commit()
    except SQLAlchemyError:
        await db.rollback()  # 조회·변경 중 DB 오류가 나면 되돌린다
        raise                # 오류는 그대로 올려 보낸다 (500)