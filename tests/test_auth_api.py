import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.core import auth
from app.core.db.databases import async_engine, async_get_db
from app.core.exceptions import InvalidCredentialsError
from app.core.security import (
    ACCESS_TOKEN_TYPE,
    REFRESH_TOKEN_TYPE,
    create_access_token,
    create_refresh_token,
    decode_token,
)
from app.main import app
from app.services import auth as auth_service
from app.services import users as user_service


USERS = "/api/v1/users"
LOGIN = f"{USERS}/login"
ME = f"{USERS}/me"
FORM = {"username": "day05@example.com", "password": "Example-123"}
INVALID_CREDENTIALS = {"detail": "이메일 또는 비밀번호가 올바르지 않습니다."}
INVALID_TOKEN = {"detail": "인증 정보가 유효하지 않습니다."}


def make_user(**overrides):
    values = {
        "id": 7, "email": FORM["username"], "name": "Login User",
        "phone_number": "010-0000-1234", "gender": "F", "department": "MEDICAL",
        "role": "STAFF", "is_active": True, "created_at": datetime(2026, 12, 9),
        "updated_at": None, "hashed_password": "mock-hash",
    }
    return SimpleNamespace(**(values | overrides))


class AuthAPITests(unittest.TestCase):
    def setUp(self):
        self.db = AsyncMock()

        async def fake_db():
            yield self.db

        self.enterContext(patch.dict(app.dependency_overrides, {async_get_db: fake_db}))
        self.enterContext(patch.object(
            type(async_engine), "connect", side_effect=AssertionError("DB access forbidden")
        ))
        self.client = self.enterContext(TestClient(app))

    # ----- POST /users/login -----
    def test_login_returns_access_token_and_refresh_cookie(self):
        authenticate = AsyncMock(return_value=make_user())
        with patch.object(auth_service, "authenticate_user", authenticate):
            response = self.client.post(LOGIN, data=FORM)

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(set(body), {"access_token", "token_type"})
        self.assertEqual(body["token_type"], "bearer")
        self.assertEqual(decode_token(body["access_token"], ACCESS_TOKEN_TYPE), 7)
        authenticate.assert_awaited_once_with(self.db, FORM["username"], FORM["password"])

        cookie_value, *attributes = response.headers["set-cookie"].split(";")
        refresh_token = cookie_value.removeprefix("refresh_token=")
        self.assertEqual(decode_token(refresh_token, REFRESH_TOKEN_TYPE), 7)
        attributes = {part.strip().lower() for part in attributes}
        for attribute in ("httponly", "max-age=604800", "path=/api/v1/users", "samesite=lax"):
            with self.subTest(attribute=attribute):
                self.assertIn(attribute, attributes)
        self.assertNotIn("secure", attributes)  # 로컬 기본값 REFRESH_COOKIE_SECURE=False
        self.assertNotIn("refresh_token", response.text)

    def test_login_accepts_multipart_form_like_frontend(self):
        # 프론트 apis.js는 FormData(multipart/form-data)로 보낸다
        multipart = {key: (None, value) for key, value in FORM.items()}
        with patch.object(auth_service, "authenticate_user", AsyncMock(return_value=make_user())):
            response = self.client.post(LOGIN, files=multipart)
        self.assertEqual(response.status_code, 200)

    def test_login_failure_returns_korean_401_without_cookie(self):
        with patch.object(
            auth_service, "authenticate_user", AsyncMock(side_effect=InvalidCredentialsError())
        ):
            response = self.client.post(LOGIN, data=FORM)
        self.assertEqual((response.status_code, response.json()), (401, INVALID_CREDENTIALS))
        self.assertEqual(response.headers["www-authenticate"], "Bearer")
        self.assertNotIn("set-cookie", response.headers)

    def test_login_missing_fields_return_422(self):
        for missing in FORM:
            with self.subTest(missing=missing):
                data = {k: v for k, v in FORM.items() if k != missing}
                with patch.object(auth_service, "authenticate_user") as authenticate:
                    response = self.client.post(LOGIN, data=data)
                self.assertEqual(response.status_code, 422)
                authenticate.assert_not_called()

    # ----- GET /users/me -----
    def test_me_returns_current_user_without_password(self):
        with patch.object(
            auth.user_repository, "get_user_by_id", AsyncMock(return_value=make_user())
        ):
            response = self.client.get(
                ME, headers={"Authorization": f"Bearer {create_access_token(7)}"}
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["id"], 7)
        self.assertEqual(response.json()["role"], "STAFF")
        self.assertFalse({"password", "hashed_password"} & response.json().keys())

    def test_me_rejects_missing_or_wrong_tokens(self):
        cases = {
            "no_header": {},
            "refresh_token": {"Authorization": f"Bearer {create_refresh_token(7)}"},
            "garbage": {"Authorization": "Bearer abc"},
        }
        for name, headers in cases.items():
            with self.subTest(case=name):
                response = self.client.get(ME, headers=headers)
                self.assertEqual((response.status_code, response.json()), (401, INVALID_TOKEN))
                self.assertEqual(response.headers["www-authenticate"], "Bearer")

    # ----- 라우터 등록 순서 -----
    def test_existing_user_detail_route_still_works(self):
        # Stage 5 ④: /users/{user_id}는 관리자 전용 → 관리자 토큰으로 호출
        admin = make_user(id=1, role="ADMIN")
        with (
            patch.object(auth.user_repository, "get_user_by_id", AsyncMock(return_value=admin)),
            patch.object(user_service, "get_user", AsyncMock(return_value=make_user())) as get_user,
        ):
            response = self.client.get(f"{USERS}/7", headers={"Authorization": f"Bearer {create_access_token(1)}"})
        self.assertEqual(response.status_code, 200)
        get_user.assert_awaited_once_with(self.db, 7)


if __name__ == "__main__":
    unittest.main()
