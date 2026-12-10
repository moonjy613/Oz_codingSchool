import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError

from app.core.auth import get_current_user
from app.core.db.databases import async_engine, async_get_db
from app.core.exceptions import UserNotFoundError
from app.main import app
from app.schemas.users import UserUpdate
from app.services import users as service
from test_user_validation import VALID_USER


USERS = "/api/v1/users"

# Stage 5 ④: /users/{user_id}는 관리자 전용이 되어 테스트도 관리자로 로그인한 상태로 호출한다
ADMIN = SimpleNamespace(id=999, role="ADMIN", is_active=True)


class UserServicePolicyTests(unittest.IsolatedAsyncioTestCase):
    async def test_inactive_or_missing_user_never_writes(self):
        for user in (None, SimpleNamespace(is_active=False)):
            with self.subTest(inactive=user is not None):
                db = AsyncMock()
                db.get.return_value = user
                with patch.object(service.user_repository, "update_user") as update:
                    with self.assertRaises(UserNotFoundError):
                        await service.update_user(db, 1, UserUpdate(name="Updated"))
                update.assert_not_awaited()
                db.execute.assert_not_awaited()
                db.flush.assert_not_awaited()
                db.commit.assert_not_awaited()

    async def test_name_only_update_preserves_legacy_phone_and_password(self):
        user = SimpleNamespace(is_active=True, phone_number="legacy", hashed_password="legacy-hash")
        db = AsyncMock()
        db.get.return_value = user
        with patch.object(service.user_repository, "update_user", return_value=user) as update:
            result = await service.update_user(db, 1, UserUpdate(name="Updated"))
        self.assertIs(result, user)
        update.assert_awaited_once_with(db, user, {"name": "Updated"})
        db.commit.assert_awaited_once()


class UserAPIPolicyTests(unittest.TestCase):
    def setUp(self):
        self.db = AsyncMock()

        async def fake_db():
            yield self.db

        self.enterContext(patch.dict(app.dependency_overrides, {
            async_get_db: fake_db,
            get_current_user: lambda: ADMIN,
        }))
        self.enterContext(patch.object(
            type(async_engine), "connect", side_effect=AssertionError("DB access forbidden")
        ))
        self.client = self.enterContext(TestClient(app))

    def test_patch_missing_and_inactive_return_korean_404(self):
        for user in (None, SimpleNamespace(is_active=False)):
            with self.subTest(inactive=user is not None):
                self.db.get.return_value = user
                response = self.client.patch(f"{USERS}/1", json={"name": "Updated"})
                self.assertEqual(
                    (response.status_code, response.json()),
                    (404, {"detail": "회원을 찾을 수 없습니다."}),
                )
        self.db.commit.assert_not_awaited()

    def test_post_rejects_reused_email_phone_or_both(self):
        for active in (True, False):
            for email_match, phone_match in ((True, False), (False, True), (True, True)):
                with self.subTest(active=active, email=email_match, phone=phone_match):
                    existing = SimpleNamespace(is_active=active)
                    with (
                        patch.object(service.user_repository, "get_user_by_email",
                                     return_value=existing if email_match else None),
                        patch.object(service.user_repository, "get_user_by_phone_number",
                                     return_value=existing if phone_match else None),
                        patch.object(service.user_repository, "create_user") as create,
                    ):
                        response = self.client.post(USERS, json=VALID_USER)
                    expected = "이메일" if email_match else "휴대폰 번호"
                    self.assertEqual(
                        (response.status_code, response.json()),
                        (409, {"detail": f"이미 사용 중인 {expected}입니다."}),
                    )
                    create.assert_not_awaited()

    def test_patch_1062_keeps_409_with_korean_detail(self):
        error = IntegrityError("UPDATE users", {}, Exception(1062, "duplicate"))
        with patch.object(service, "update_user", side_effect=error):
            response = self.client.patch(f"{USERS}/1", json={"name": "Updated"})
        self.assertEqual(
            (response.status_code, response.json()),
            (409, {"detail": "이미 사용 중인 회원 정보입니다."}),
        )

    def test_patch_response_excludes_password_and_hash(self):
        user = SimpleNamespace(
            id=1, email=VALID_USER["email"], name="Updated",
            phone_number="legacy", gender="F", department="DEV", role="PENDING",
            is_active=True, created_at=datetime(2026, 12, 4), updated_at=None,
            password="Example-123", hashed_password="mock-hash",
        )
        self.db.get.return_value = user
        with patch.object(service.user_repository, "update_user", return_value=user):
            response = self.client.patch(f"{USERS}/1", json={"name": "Updated"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["phone_number"], "legacy")
        self.assertFalse({"password", "hashed_password"} & response.json().keys())
        self.assertNotIn("Example-123", response.text)
        self.assertNotIn("mock-hash", response.text)
