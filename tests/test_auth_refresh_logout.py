import unittest
from datetime import timedelta
from unittest.mock import AsyncMock, patch

import jwt
from fastapi.testclient import TestClient
from httpx import Cookies

from app.core.config import settings
from app.core.db.databases import async_engine, async_get_db
from app.core.security import (
    ACCESS_TOKEN_TYPE,
    REFRESH_TOKEN_TYPE,
    _create_token,
    create_access_token,
    create_refresh_token,
)
from app.main import app
from app.services import auth as auth_service
from tests.test_auth_api import INVALID_TOKEN, ME, USERS, make_user


REFRESH = f"{USERS}/refresh"
LOGOUT = f"{USERS}/logout"


class RefreshLogoutAPITests(unittest.TestCase):
    def setUp(self):
        self.db = AsyncMock()

        async def fake_db():
            yield self.db

        self.enterContext(patch.dict(app.dependency_overrides, {async_get_db: fake_db}))
        self.enterContext(patch.object(
            type(async_engine), "connect", side_effect=AssertionError("DB 접근 금지")
        ))
        self.client = self.enterContext(TestClient(app))
        self.get_user = self.enterContext(patch.object(
            auth_service.user_repository, "get_user_by_id", AsyncMock(return_value=make_user())
        ))

    def assert_refresh_cookie_deleted(self, response):
        cookie, *attributes = response.headers["set-cookie"].split(";")
        self.assertEqual(cookie, 'refresh_token=""')
        attributes = {attribute.strip().lower() for attribute in attributes}
        self.assertIn("max-age=0", attributes)
        self.assertIn("path=/api/v1/users", attributes)
        self.assertIn("httponly", attributes)
        self.assertIn("samesite=lax", attributes)
        self.assertEqual("secure" in attributes, settings.REFRESH_COOKIE_SECURE)

    def assert_refresh_rejected(self, response):
        self.assertEqual((response.status_code, response.json()), (401, INVALID_TOKEN))
        self.assertEqual(response.headers["www-authenticate"], "Bearer")
        self.assert_refresh_cookie_deleted(response)

    def set_refresh_cookie(self, token):
        self.client.cookies.set("refresh_token", token, path=USERS)

    def test_refresh_issues_access_token_without_rotating_cookie(self):
        token = create_refresh_token(7)
        self.set_refresh_cookie(token)

        response = self.client.post(REFRESH)
        self.assertEqual(response.status_code, 200)
        self.get_user.assert_awaited_once_with(self.db, 7)
        self.assertEqual(response.json()["token_type"], "bearer")
        self.assertNotIn("set-cookie", response.headers)
        self.assertEqual(self.client.cookies.get("refresh_token"), token)

        me = self.client.get(
            ME, headers={"Authorization": f"Bearer {response.json()['access_token']}"}
        )
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()["id"], 7)

    def test_refresh_rejects_missing_or_invalid_cookie(self):
        valid_token = create_refresh_token(7)
        forged = jwt.encode(
            jwt.decode(valid_token, options={"verify_signature": False}),
            "test-" + settings.JWT_SECRET_KEY,
            algorithm=settings.JWT_ALGORITHM,
        )
        cases = {
            "쿠키 없음": None,
            "빈 쿠키": "",
            "위조": forged,
            "만료": _create_token(7, REFRESH_TOKEN_TYPE, timedelta(seconds=-1)),
            "액세스 토큰": create_access_token(7),
        }
        for name, token in cases.items():
            with self.subTest(case=name):
                self.client.cookies = Cookies()
                if token is not None:
                    self.set_refresh_cookie(token)
                self.assert_refresh_rejected(self.client.post(REFRESH))
        self.get_user.assert_not_awaited()

    def test_refresh_rejects_missing_or_inactive_user(self):
        for user in (None, make_user(is_active=False)):
            with self.subTest(user_exists=user is not None):
                self.get_user.reset_mock()
                self.get_user.return_value = user
                self.set_refresh_cookie(create_refresh_token(7))
                self.assert_refresh_rejected(self.client.post(REFRESH))
                self.get_user.assert_awaited_once_with(self.db, 7)

    def test_pending_user_can_refresh(self):
        self.get_user.return_value = make_user(role="PENDING")
        self.set_refresh_cookie(create_refresh_token(7))

        self.assertEqual(self.client.post(REFRESH).status_code, 200)
        self.get_user.assert_awaited_once_with(self.db, 7)

    def test_logout_without_authorization_is_idempotent(self):
        self.set_refresh_cookie(create_refresh_token(7))

        for attempt in range(2):
            with self.subTest(attempt=attempt):
                response = self.client.post(LOGOUT)
                self.assertEqual(response.status_code, 204)
                self.assertEqual(response.content, b"")
                self.assert_refresh_cookie_deleted(response)
        self.get_user.assert_not_awaited()

    def test_logout_ignores_expired_bearer(self):
        token = _create_token(7, ACCESS_TOKEN_TYPE, timedelta(seconds=-1))

        response = self.client.post(LOGOUT, headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(response.status_code, 204)
        self.assert_refresh_cookie_deleted(response)
        self.get_user.assert_not_awaited()
