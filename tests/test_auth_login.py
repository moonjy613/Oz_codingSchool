import unittest
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException

from app.core import auth
from app.core.exceptions import InvalidCredentialsError
from app.core.security import (
    ACCESS_TOKEN_TYPE,
    _create_token,
    create_access_token,
    create_refresh_token,
    hash_password,
)
from app.models.users import Role
from app.services import auth as auth_service


PASSWORD = "Example-123"
HASHED = hash_password(PASSWORD)


def make_user(**overrides):
    values = {"id": 7, "hashed_password": HASHED, "is_active": True, "role": Role.STAFF}
    return SimpleNamespace(**(values | overrides))


class AuthenticateUserTests(unittest.IsolatedAsyncioTestCase):
    async def authenticate(self, user, password=PASSWORD):
        db = AsyncMock()
        with patch.object(
            auth_service.user_repository, "get_user_by_email", AsyncMock(return_value=user)
        ) as get_by_email:
            result = await auth_service.authenticate_user(db, "day05@example.com", password)
        get_by_email.assert_awaited_once_with(db, "day05@example.com")
        return result

    async def test_active_user_with_correct_password(self):
        user = make_user()
        self.assertIs(await self.authenticate(user), user)

    async def test_pending_user_can_log_in(self):
        user = make_user(role=Role.PENDING)
        self.assertIs(await self.authenticate(user), user)

    async def test_failures_raise_same_error(self):
        cases = {
            "no_user": (None, PASSWORD),
            "no_hash": (make_user(hashed_password=None), PASSWORD),
            "wrong_password": (make_user(), "Wrong-123"),
            "inactive": (make_user(is_active=False), PASSWORD),
        }
        for name, (user, password) in cases.items():
            with self.subTest(case=name):
                with self.assertRaises(InvalidCredentialsError):
                    await self.authenticate(user, password)

    async def test_missing_user_still_verifies_password(self):
        with patch.object(auth_service, "verify_password", return_value=False) as verify:
            with self.assertRaises(InvalidCredentialsError):
                await self.authenticate(None)
        verify.assert_called_once()


class GetCurrentUserTests(unittest.IsolatedAsyncioTestCase):
    async def current_user(self, token, user=None):
        db = AsyncMock()
        with patch.object(
            auth.user_repository, "get_user_by_id", AsyncMock(return_value=user)
        ) as get_by_id:
            result = await auth.get_current_user(token=token, db=db)
        return result, get_by_id

    def assert_unauthorized(self, ctx):
        self.assertEqual(ctx.exception.status_code, 401)
        self.assertEqual(ctx.exception.detail, auth.INVALID_TOKEN)
        self.assertEqual(ctx.exception.headers, {"WWW-Authenticate": "Bearer"})

    async def test_valid_access_token_returns_user(self):
        user = make_user()
        result, get_by_id = await self.current_user(create_access_token(7), user)
        self.assertIs(result, user)
        get_by_id.assert_awaited_once()
        self.assertEqual(get_by_id.await_args.args[1], 7)

    async def test_pending_user_is_returned(self):
        user = make_user(role=Role.PENDING)
        result, _ = await self.current_user(create_access_token(7), user)
        self.assertIs(result, user)

    async def test_bad_tokens_rejected_without_db(self):
        expired = _create_token(7, ACCESS_TOKEN_TYPE, timedelta(seconds=-1))
        cases = {
            "none": None,
            "empty": "",
            "garbage": "abc",
            "refresh_token": create_refresh_token(7),
            "expired": expired,
        }
        for name, token in cases.items():
            with self.subTest(case=name):
                get_by_id = AsyncMock(return_value=make_user())
                with patch.object(auth.user_repository, "get_user_by_id", get_by_id):
                    with self.assertRaises(HTTPException) as ctx:
                        await auth.get_current_user(token=token, db=AsyncMock())
                self.assert_unauthorized(ctx)
                get_by_id.assert_not_awaited()

    async def test_missing_or_inactive_user_rejected(self):
        for user in (None, make_user(is_active=False)):
            with self.subTest(inactive=user is not None):
                with self.assertRaises(HTTPException) as ctx:
                    await self.current_user(create_access_token(7), user)
                self.assert_unauthorized(ctx)


if __name__ == "__main__":
    unittest.main()
