import asyncio
import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi.exceptions import RequestValidationError
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.core.auth import get_current_user
from app.core.db.databases import async_engine, async_get_db
from app.core.exception_handlers import InternalServerErrorMiddleware
from app.core.exceptions import (
    DuplicateEmailError,
    DuplicatePhoneNumberError,
    UserNotFoundError,
)
from app.main import app
from app.schemas.users import UserResponse
from app.services import users as user_service


USERS = "/api/v1/users"

# Stage 5 ④: /users/{user_id}는 관리자 전용이 되어 테스트도 관리자로 로그인한 상태로 호출한다
ADMIN = SimpleNamespace(id=999, role="ADMIN", is_active=True)
LOGGER = "app.core.exception_handlers"
SECRET = "fake-sensitive-marker"
VALID_USER = {
    "email": "day05@example.com",
    "name": "Test User",
    "phone_number": "010-0000-1234",
    "password": "FakeTestPass1!",
    "gender": "F",
    "department": "DEV",
}


class ExceptionHandlerTests(unittest.TestCase):
    def setUp(self):
        async def fake_db():
            yield object()

        self.enterContext(patch.dict(app.dependency_overrides, {
            async_get_db: fake_db,
            get_current_user: lambda: ADMIN,
        }))
        self.enterContext(patch.object(
            type(async_engine), "connect", side_effect=AssertionError("DB access forbidden")
        ))
        self.client = self.enterContext(TestClient(app, raise_server_exceptions=True))

    def assert_validation(self, response, error_type, loc, *secrets):
        self.assertEqual(response.status_code, 422)
        self.assertEqual(set(response.json()), {"detail"})
        details = response.json()["detail"]
        self.assertTrue(all(set(detail) == {"type", "loc", "msg"} for detail in details))
        error = next(detail for detail in details if detail["type"] == error_type)
        self.assertEqual(error["loc"], loc)
        self.assertTrue(error["msg"])
        for secret in secrets:
            self.assertNotIn(secret, response.text)
        return error

    def test_password_validation(self):
        for password, error_type in [("short7", "string_too_short"), (" " * 8, "value_error")]:
            with self.subTest(error_type=error_type):
                response = self.client.post(USERS, json={**VALID_USER, "password": password})
                self.assert_validation(response, error_type, ["body", "password"], password)

    def test_model_validation_does_not_echo_body(self):
        response = self.client.patch(f"{USERS}/1", json={"email": None, "password": SECRET})
        self.assert_validation(response, "value_error", ["body"], SECRET)

    def test_invalid_email_and_phone(self):
        response = self.client.post(USERS, json={
            **VALID_USER, "email": SECRET, "phone_number": "010-FAKE-1234",
        })
        self.assert_validation(response, "value_error", ["body", "email"], SECRET)
        self.assert_validation(
            response, "string_pattern_mismatch", ["body", "phone_number"], "010-FAKE-1234"
        )

    def test_malformed_json(self):
        response = self.client.post(
            USERS, content='{"password":"' + SECRET + '",',
            headers={"Content-Type": "application/json"},
        )
        offset = response.json()["detail"][0]["loc"][-1]
        self.assertIs(type(offset), int)
        self.assert_validation(response, "json_invalid", ["body", offset], SECRET)

    def test_extra_field_name_and_value_are_redacted(self):
        response = self.client.post(USERS, json={**VALID_USER, SECRET: "fake-extra-value"})
        self.assert_validation(
            response, "extra_forbidden", ["body", "<redacted>"], SECRET, "fake-extra-value"
        )

    def test_custom_message_is_not_returned(self):
        error = RequestValidationError([{
            "type": "value_error", "loc": ("body", "password"),
            "msg": SECRET, "input": SECRET, "ctx": {"error": SECRET},
        }], body={"password": SECRET})
        with patch.object(user_service, "create_user", side_effect=error):
            response = self.client.post(USERS, json=VALID_USER)
        self.assert_validation(response, "value_error", ["body", "password"], SECRET)

    def test_unknown_validation_type_has_safe_fallback(self):
        error = RequestValidationError([{
            "type": SECRET, "loc": ("body", SECRET), "msg": SECRET,
        }])
        with patch.object(user_service, "create_user", side_effect=error):
            response = self.client.post(USERS, json=VALID_USER)
        detail = self.assert_validation(
            response, "validation_error", ["body", "<redacted>"], SECRET
        )
        self.assertEqual(detail["msg"], "Invalid input")

    def test_business_exceptions_keep_status_and_detail(self):
        cases = [
            ("DELETE", f"{USERS}/1", "delete_user", UserNotFoundError(), 404,
             "회원을 찾을 수 없습니다.", {}),
            ("PATCH", f"{USERS}/1", "update_user", UserNotFoundError(), 404,
             "회원을 찾을 수 없습니다.", {"json": {"name": "Test"}}),
            ("POST", USERS, "create_user", DuplicateEmailError(), 409,
             "이미 사용 중인 이메일입니다.", {"json": VALID_USER}),
            ("POST", USERS, "create_user", DuplicatePhoneNumberError(), 409,
             "이미 사용 중인 휴대폰 번호입니다.", {"json": VALID_USER}),
            ("PATCH", f"{USERS}/1", "update_user", DuplicateEmailError(), 409,
             "이미 사용 중인 이메일입니다.", {"json": {"email": VALID_USER["email"]}}),
        ]
        for method, url, service, error, status, detail, kwargs in cases:
            with self.subTest(method=method, detail=detail):
                with patch.object(user_service, service, side_effect=error):
                    response = self.client.request(method, url, **kwargs)
                self.assertEqual(response.status_code, status)
                self.assertEqual(response.json(), {"detail": detail})

    def test_database_error_returns_fixed_json_and_safe_log(self):
        error = OperationalError("SELECT " + SECRET, {"password": SECRET}, ValueError(SECRET))
        with self.assertLogs(LOGGER, level="ERROR") as logs:
            with patch.object(user_service, "create_user", side_effect=error):
                response = self.client.post(USERS, json=VALID_USER)
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json(), {"detail": "서버 내부 오류가 발생했습니다."})
        self.assertNotIn(SECRET, response.text)
        self.assertNotIn(SECRET, "\n".join(logs.output))
        self.assertIn("category=database", logs.output[0])
        self.assertIsNone(logs.records[0].exc_info)

    def test_successful_crud_responses_keep_contract(self):
        user = UserResponse(
            **VALID_USER, id=1, role="PENDING", is_active=True,
            created_at=datetime(2026, 12, 4), updated_at=None,
        )
        expected = user.model_dump(mode="json")
        with patch.object(user_service, "create_user", return_value=user):
            created = self.client.post(USERS, json=VALID_USER)
        self.assertEqual((created.status_code, created.json()), (201, expected))

        updated_user = user.model_copy(update={"name": "Updated"})
        with patch.object(user_service, "update_user", return_value=updated_user):
            updated = self.client.patch(f"{USERS}/1", json={"name": "Updated"})
        self.assertEqual((updated.status_code, updated.json()), (200, {
            **expected, "name": "Updated",
        }))

        with patch.object(user_service, "delete_user", return_value=None):
            deleted = self.client.delete(f"{USERS}/1")
        self.assertEqual((deleted.status_code, deleted.content), (204, b""))
        self.assertNotIn("password", created.json())
        self.assertNotIn("hashed_password", updated.json())

    def test_practice_routes(self):
        users = self.client.get("/practice_api/users")
        self.assertEqual(users.status_code, 200)
        first = users.json()[0]
        self.assertEqual(set(first), {"id", "name", "age", "email"})
        detail = self.client.get(f"/practice_api/users/{first['id']}")
        self.assertEqual((detail.status_code, detail.json()), (200, first))

        missing = self.client.get("/practice_api/users/-1")
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(missing.json(), {"detail": "해당 회원을 찾을 수 없습니다."})
        invalid = self.client.get(f"/practice_api/users/{SECRET}")
        self.assert_validation(invalid, "int_parsing", ["path", "user_id"], SECRET)

    def test_app_lifespan_and_healthcheck(self):
        with TestClient(app, raise_server_exceptions=True) as client:
            response = client.get("/healthcheck")
            self.assertEqual((response.status_code, response.json()), (200, {"status": "ok"}))


class MiddlewareTests(unittest.IsolatedAsyncioTestCase):
    async def test_started_response_is_not_sent_twice(self):
        start = {"type": "http.response.start", "status": 200, "headers": []}

        async def failing_app(scope, receive, send):
            await send(start)
            raise ValueError(SECRET)

        send = AsyncMock()
        with self.assertLogs(LOGGER, level="ERROR") as logs:
            with self.assertRaisesRegex(RuntimeError, "HTTP response failed after it started"):
                await InternalServerErrorMiddleware(failing_app)(
                    {"type": "http"}, AsyncMock(), send
                )
        send.assert_awaited_once_with(start)
        self.assertIn("category=application, response_started=True", logs.output[0])
        self.assertNotIn(SECRET, logs.output[0])
        self.assertIsNone(logs.records[0].exc_info)

    async def test_cancellation_propagates(self):
        downstream = AsyncMock(side_effect=asyncio.CancelledError)
        send = AsyncMock()
        with self.assertNoLogs(LOGGER, level="ERROR"):
            with self.assertRaises(asyncio.CancelledError):
                await InternalServerErrorMiddleware(downstream)(
                    {"type": "http"}, AsyncMock(), send
                )
        send.assert_not_awaited()

    async def test_non_http_scope_is_passed_through(self):
        for scope_type in ("lifespan", "websocket"):
            with self.subTest(scope_type=scope_type):
                scope, receive, send = {"type": scope_type}, AsyncMock(), AsyncMock()
                original = RuntimeError("downstream")
                downstream = AsyncMock(side_effect=original)
                with self.assertRaises(RuntimeError) as caught:
                    await InternalServerErrorMiddleware(downstream)(scope, receive, send)
                self.assertIs(caught.exception, original)
                downstream.assert_awaited_once_with(scope, receive, send)
                send.assert_not_awaited()
