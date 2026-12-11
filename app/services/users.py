from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.users import Department, Role, User
from app.schemas.users import UserCreate, UserUpdate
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

        if user is None or not user.is_active:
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


# MySQL 중복 오류(1062)의 메시지 꺼내기
def _get_duplicate_error_message(exc: IntegrityError) -> str:
    args = getattr(exc.orig, "args", ())

    if len(args) >= 2 and args[0] == 1062:
        return str(args[1])

    return ""


# 회원 생성 Service
async def create_user(
    db: AsyncSession,
    data: UserCreate
) -> User:

    # 1. 이메일 중복 확인
    existing_user = await user_repository.get_user_by_email(
        db,
        data.email
    )

    if existing_user is not None:
        raise DuplicateEmailError()

    # 2. 전화번호 중복 확인
    existing_user = await user_repository.get_user_by_phone_number(
        db,
        data.phone_number
    )

    if existing_user is not None:
        raise DuplicatePhoneNumberError()

    # 3. 새 회원 만들기 (비밀번호는 해시, 권한은 PENDING)
    user = User(
        email=data.email,
        hashed_password=hash_password(data.password),
        name=data.name,
        phone_number=data.phone_number,
        gender=data.gender,
        department=data.department,
        role=Role.PENDING,
    )

    # 4. 저장하고 확정하기
    try:
        await user_repository.create_user(db, user)
        await db.commit()

    except IntegrityError as exc:
        await db.rollback()

        message = _get_duplicate_error_message(exc)

        if message.endswith("for key 'users.email'"):
            raise DuplicateEmailError() from exc

        if message.endswith("for key 'users.phone_number'"):
            raise DuplicatePhoneNumberError() from exc

        raise

    except Exception:
        await db.rollback()
        raise

    # 5. DB가 만든 값(id, created_at) 불러오기
    await db.refresh(user)

    return user


# ----- 삭제 (담당: 지혜) -----
# Stage 5 ②-0 (MJY): Soft Delete에서 실제 삭제로 변경. 탈퇴한 이메일·전화번호로 재가입 가능
async def delete_user(db: AsyncSession, user_id: int) -> None:
    try:
        user = await user_repository.get_user_by_id(db, user_id)
        if user is None or not user.is_active:
            raise UserNotFoundError  # 없는 회원 + 예전에 Soft Delete된 회원 → 404

        await user_repository.delete_user(db, user)
        await db.commit()
    except SQLAlchemyError:
        await db.rollback()  # 조회·변경 중 DB 오류가 나면 되돌린다
        raise                # 오류는 그대로 올려 보낸다 (500)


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
