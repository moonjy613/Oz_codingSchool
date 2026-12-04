from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.users import Department, User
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
# 회원 목록 조회 Service
async def get_users(
    db: AsyncSession,
    keyword: str | None = None,
    department: Department | None = None
) -> list[User]:

    return await user_repository.get_users(
        db,
        keyword,
        department
    )


# 개별 회원 조회 Service
async def get_user(
    db: AsyncSession,
    user_id: int
) -> User:

    user = await user_repository.get_user_by_id(
        db,
        user_id
    )

    # 회원이 없거나 비활성 상태이면 조회 불가
    if user is None or not user.is_active:
        raise UserNotFoundError()

    return user