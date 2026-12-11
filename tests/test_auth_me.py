import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from app.core.auth import get_current_user
from app.core.db.databases import async_engine, async_get_db
from app.core.exceptions import DuplicatePhoneNumberError, InvalidCurrentPasswordError
from app.core.security import hash_password, verify_password
from app.main import app
from app.schemas.users import MyInfoUpdate, PasswordChange
from app.services import me as me_service


ME = "/api/v1/users/me"
PASSWORD_URL = f"{ME}/password"
CURRENT = "Example-123"
HASHED = hash_password(CURRENT)


def make_user(**overrides):
    values = {
        "id": 7, "email": "me@example.com", "name": "Me User",
        "phone_number": "010-0000-1234", "gender": "F", "department": "DEV",
        "role": "STAFF", "is_active": True, "created_at": datetime(2026, 12, 10),
        "updated_at": None, "hashed_password": HASHED,
    }
    return SimpleNamespace(**(values | overrides))


# ----- Schema -----
class MeSchemaTests(unittest.TestCase):
    def test_my_info_update_allows_only_department_and_phone(self):
        self.assertEqual(MyInfoUpdate(department="MEDICAL").department.value, "MEDICAL")
        self.assertEqual(MyInfoUpdate(phone_number="010-1111-2222").phone_number, "010-1111-2222")
        for payload in ({}, {"department": None}, {"phone_number": None}, {"email": "a@b.com"},
                        {"name": "x"}, {"department": "developer"}, {"phone_number": "010 1111"}):
            with self.subTest(payload=payload):
                with self.assertRaises(ValidationError):
                    MyInfoUpdate.model_validate(payload)

    def test_password_change_rules(self):
        PasswordChange(current_password="x", new_password="a" * 8)
        for payload in (
            {"current_password": "", "new_password": "a" * 8},
            {"current_password": "x", "new_password": "a" * 7},
            {"current_password": "x", "new_password": " " * 8},
            {"current_password": "x"},
            {"current_password": "x", "new_password": "a" * 8, "extra": 1},
        ):
            with self.subTest(payload=payload):
                with self.assertRaises(ValidationError):
                    PasswordChange.model_validate(payload)


# ----- Service -----
class MeServiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_update_saves_only_given_fields(self):
        user, db = make_user(), AsyncMock()
        with (
            patch.object(me_service.user_repository, "get_user_by_phone_number", AsyncMock(return_value=None)),
            patch.object(me_service.user_repository, "update_user", AsyncMock(return_value=user)) as update,
        ):
            result = await me_service.update_my_info(db, user, MyInfoUpdate(phone_number="010-1111-2222"))
        self.assertIs(result, user)
        update.assert_awaited_once_with(db, user, {"phone_number": "010-1111-2222"})
        db.commit.assert_awaited_once()

    async def test_update_allows_own_phone_and_rejects_other_users_phone(self):
        for owner_id, should_fail in ((7, False), (8, True)):
            with self.subTest(owner_id=owner_id):
                user, db = make_user(), AsyncMock()
                with (
                    patch.object(me_service.user_repository, "get_user_by_phone_number",
                                 AsyncMock(return_value=SimpleNamespace(id=owner_id))),
                    patch.object(me_service.user_repository, "update_user", AsyncMock(return_value=user)) as update,
                ):
                    data = MyInfoUpdate(phone_number="010-0000-1234")
                    if should_fail:
                        with self.assertRaises(DuplicatePhoneNumberError):
                            await me_service.update_my_info(db, user, data)
                        update.assert_not_awaited()
                        db.commit.assert_not_awaited()
                    else:
                        await me_service.update_my_info(db, user, data)
                        db.commit.assert_awaited_once()

    async def test_update_maps_mysql_duplicate_to_conflict(self):
        user, db = make_user(), AsyncMock()
        error = IntegrityError("UPDATE users", {}, Exception(1062, "duplicate"))
        with (
            patch.object(me_service.user_repository, "get_user_by_phone_number", AsyncMock(return_value=None)),
            patch.object(me_service.user_repository, "update_user", AsyncMock(side_effect=error)),
        ):
            with self.assertRaises(DuplicatePhoneNumberError):
                await me_service.update_my_info(db, user, MyInfoUpdate(phone_number="010-1111-2222"))
        db.rollback.assert_awaited_once()

    async def test_wrong_or_missing_current_password_raises(self):
        for user in (make_user(), make_user(hashed_password=None)):
            with self.subTest(has_hash=user.hashed_password is not None):
                db = AsyncMock()
                with patch.object(me_service.user_repository, "update_user") as update:
                    with self.assertRaises(InvalidCurrentPasswordError):
                        await me_service.change_my_password(
                            db, user, PasswordChange(current_password="Wrong-123", new_password="New-12345")
                        )
                update.assert_not_called()
                db.commit.assert_not_awaited()

    async def test_correct_current_password_saves_new_hash(self):
        for new_password in ("New-12345", CURRENT):  # 현재와 같은 비밀번호도 허용 (결정 4)
            with self.subTest(same=new_password == CURRENT):
                user, db = make_user(), AsyncMock()
                with patch.object(me_service.user_repository, "update_user", AsyncMock(return_value=user)) as update:
                    await me_service.change_my_password(
                        db, user, PasswordChange(current_password=CURRENT, new_password=new_password)
                    )
                (_, _, updates), _ = update.await_args
                self.assertEqual(set(updates), {"hashed_password"})
                self.assertTrue(verify_password(new_password, updates["hashed_password"]))
                db.commit.assert_awaited_once()

    async def test_delete_me_reuses_hard_delete(self):
        user, db = make_user(), AsyncMock()
        with patch.object(me_service.user_service, "delete_user", AsyncMock()) as delete:
            await me_service.delete_me(db, user)
        delete.assert_awaited_once_with(db, 7)


# ----- API -----
class MeAPITests(unittest.TestCase):
    def setUp(self):
        self.db = AsyncMock()
        self.user = make_user()

        async def fake_db():
            yield self.db

        self.enterContext(patch.dict(app.dependency_overrides, {
            async_get_db: fake_db,
            get_current_user: lambda: self.user,
        }))
        self.enterContext(patch.object(
            type(async_engine), "connect", side_effect=AssertionError("DB access forbidden")
        ))
        self.client = self.enterContext(TestClient(app))

    def test_update_me_returns_user(self):
        updated = make_user(department="MEDICAL")
        with patch.object(me_service, "update_my_info", AsyncMock(return_value=updated)) as update:
            response = self.client.patch(ME, json={"department": "MEDICAL"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["department"], "MEDICAL")
        self.assertNotIn("hashed_password", response.json())
        args = update.await_args.args
        self.assertIs(args[1], self.user)

    def test_update_me_validation_and_conflict(self):
        for payload in ({}, {"email": "x@y.com"}, {"department": None}):
            with self.subTest(payload=payload):
                with patch.object(me_service, "update_my_info") as update:
                    self.assertEqual(self.client.patch(ME, json=payload).status_code, 422)
                update.assert_not_called()
        with patch.object(me_service, "update_my_info", AsyncMock(side_effect=DuplicatePhoneNumberError())):
            response = self.client.patch(ME, json={"phone_number": "010-1111-2222"})
        self.assertEqual((response.status_code, response.json()),
                         (409, {"detail": "이미 사용 중인 휴대폰 번호입니다."}))

    def test_change_password_responses(self):
        body = {"current_password": CURRENT, "new_password": "New-12345"}
        with patch.object(me_service, "change_my_password", AsyncMock()):
            response = self.client.patch(PASSWORD_URL, json=body)
        self.assertEqual((response.status_code, response.content), (204, b""))

        with patch.object(me_service, "change_my_password", AsyncMock(side_effect=InvalidCurrentPasswordError())):
            response = self.client.patch(PASSWORD_URL, json=body)
        self.assertEqual((response.status_code, response.json()),
                         (400, {"detail": "현재 비밀번호가 올바르지 않습니다."}))

        with patch.object(me_service, "change_my_password") as change:
            response = self.client.patch(PASSWORD_URL, json={"current_password": CURRENT, "new_password": "short"})
        self.assertEqual(response.status_code, 422)
        change.assert_not_called()

    def test_delete_me_clears_refresh_cookie(self):
        with patch.object(me_service, "delete_me", AsyncMock()) as delete:
            response = self.client.delete(ME)
        self.assertEqual((response.status_code, response.content), (204, b""))
        delete.assert_awaited_once()
        self.assertIs(delete.await_args.args[1], self.user)
        cookie_value, *attributes = response.headers["set-cookie"].split(";")
        attributes = {part.strip().lower() for part in attributes}
        self.assertIn(cookie_value.strip(), ('refresh_token=""', "refresh_token="))
        self.assertIn("max-age=0", attributes)
        self.assertIn("path=/api/v1/users", attributes)

    def test_me_endpoints_require_login(self):
        del app.dependency_overrides[get_current_user]
        for method, url, body in (
            ("PATCH", ME, {"department": "MEDICAL"}),
            ("PATCH", PASSWORD_URL, {"current_password": CURRENT, "new_password": "New-12345"}),
            ("DELETE", ME, None),
        ):
            with self.subTest(method=method, url=url):
                response = self.client.request(method, url, json=body)
                self.assertEqual((response.status_code, response.json()),
                                 (401, {"detail": "인증 정보가 유효하지 않습니다."}))


if __name__ == "__main__":
    unittest.main()
