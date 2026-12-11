# ----- Stage 5 ② 내 정보 (담당: 문지윤) -----
# 로그인한 본인(current_user)의 정보 수정·비밀번호 변경·탈퇴
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    DuplicatePhoneNumberError,
    InvalidCurrentPasswordError,
)
from app.core.security import hash_password, verify_password
from app.models.users import Role, User
from app.repositories import users as user_repository
from app.schemas.users import MyInfoUpdate, PasswordChange
from app.services import users as user_service


# 내 정보 수정 Service: 부서·휴대폰 (REQ-USER-007)
async def update_my_info(
    db: AsyncSession,
    user: User,
    data: MyInfoUpdate
) -> User:

    # 1. 실제 입력된 항목만 (생략한 항목은 유지)
    updates = data.model_dump(exclude_unset=True)

    try:
        # 2. 휴대폰이 다른 회원과 겹치면 409
        if "phone_number" in updates:
            existing_user = await user_repository.get_user_by_phone_number(
                db,
                updates["phone_number"]
            )
            if existing_user is not None and existing_user.id != user.id:
                raise DuplicatePhoneNumberError()

        # 3. Stage 5 ⑤ 결정 4(B): 부서가 실제로 바뀌면 STAFF는 PENDING으로 되돌려 관리자 재승인
        #    프론트는 휴대폰만 고쳐도 부서를 함께 보내므로, 보냈는지가 아니라 값이 바뀌었는지로 판단한다
        #    ADMIN은 그대로, PENDING은 이미 PENDING
        department_changed = (
            "department" in updates
            and updates["department"] != user.department
        )
        if department_changed and user.role == Role.STAFF:
            updates["role"] = Role.PENDING

        # 4. 저장하고 확정
        updated_user = await user_repository.update_user(db, user, updates)
        await db.commit()
        return updated_user

    except IntegrityError as exc:
        await db.rollback()
        # 동시에 같은 번호로 저장한 경우 (MySQL 중복 오류 1062). 바꿀 수 있는 UNIQUE 칸은 휴대폰뿐
        if getattr(exc.orig, "args", ())[:1] == (1062,):
            raise DuplicatePhoneNumberError() from exc
        raise

    except Exception:
        await db.rollback()
        raise


# 비밀번호 변경 Service (REQ-USER-008)
async def change_my_password(
    db: AsyncSession,
    user: User,
    data: PasswordChange
) -> None:

    # 1. 현재 비밀번호 확인 (틀리면 400. 401을 쓰면 프론트가 로그아웃시킨다)
    if user.hashed_password is None or not verify_password(
        data.current_password,
        user.hashed_password
    ):
        raise InvalidCurrentPasswordError()

    # 2. 새 비밀번호 해싱 후 저장 (현재와 같은 비밀번호도 허용: 설계 결정 4)
    try:
        await user_repository.update_user(
            db,
            user,
            {"hashed_password": hash_password(data.new_password)}
        )
        await db.commit()

    except Exception:
        await db.rollback()
        raise


# 탈퇴 Service (REQ-USER-009): ②-0의 실제 삭제 함수를 그대로 사용
async def delete_me(
    db: AsyncSession,
    user: User
) -> None:
    await user_service.delete_user(db, user.id)
