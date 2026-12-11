# Stage 5 ④ 관리자 테스트 (담당: 문지윤)
# 권한 의존성(require_roles), 관리자 회원 목록·권한 변경, 기존 /users/{user_id} 관리자 전용
import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.exc import OperationalError

from app.core import auth
from app.core.db.databases import async_engine, async_get_db
from app.core.exceptions import SelfRoleChangeError, UserNotFoundError
from app.core.security import create_access_token
from app.main import app
from app.models.users import Department, Role
from app.repositories import users as user_repository
from app.schemas.users import RoleUpdate
from app.services import admin as admin_service
from app.services import users as user_service


ADMIN_USERS = "/api/v1/admin/users"
ROLE_URL = f"{ADMIN_USERS}/role"
USERS = "/api/v1/users"
FORBIDDEN = {"detail": "권한이 없습니다."}
INVALID_TOKEN = {"detail": "인증 정보가 유효하지 않습니다."}
NOT_FOUND = {"detail": "회원을 찾을 수 없습니다."}
SELF_CHANGE = {"detail": "본인의 권한은 변경할 수 없습니다."}


def make_user(**overrides):
    values = {
        "id": 1, "email": "admin@example.com", "name": "Admin User",
        "phone_number": "010-0000-0001", "gender": "F", "department": "DEV",
        "role": "ADMIN", "is_active": True, "created_at": datetime(2026, 12, 10),
        "updated_at": None, "hashed_password": "mock-hash",
    }
    return SimpleNamespace(**(values | overrides))


def bearer(user_id=1):
    return {"Authorization": f"Bearer {create_access_token(user_id)}"}


class APITestBase(unittest.TestCase):
    def setUp(self):
        self.db = AsyncMock()

        async def fake_db():
            yield self.db

        self.enterContext(patch.dict(app.dependency_overrides, {async_get_db: fake_db}))
        self.enterContext(patch.object(
            type(async_engine), "connect", side_effect=AssertionError("DB access forbidden")
        ))
        self.client = self.enterContext(TestClient(app))

    def login_as(self, user):
        """실제 access token으로 요청하고, get_current_user가 DB에서 읽는 회원을 user로 바꾼다"""
        self.enterContext(patch.object(
            auth.user_repository, "get_user_by_id", AsyncMock(return_value=user)
        ))
        return bearer(user.id)


# ----- 권한 의존성 require_roles -----
class RequireRolesTests(APITestBase):
    REQUESTS = (
        ("GET", ADMIN_USERS, {}),
        ("PATCH", ROLE_URL, {"json": {"user_id": 2, "new_role": "STAFF"}}),
    )

    def test_missing_token_is_401_not_403(self):
        for method, url, kwargs in self.REQUESTS:
            with self.subTest(method=method):
                response = self.client.request(method, url, **kwargs)
                self.assertEqual((response.status_code, response.json()), (401, INVALID_TOKEN))
                self.assertEqual(response.headers["www-authenticate"], "Bearer")

    def test_staff_and_pending_get_403_without_calling_service(self):
        for role in ("STAFF", "PENDING"):
            headers = self.login_as(make_user(role=role))
            for method, url, kwargs in self.REQUESTS:
                with self.subTest(role=role, method=method):
                    with (
                        patch.object(admin_service, "get_admin_users") as get_users,
                        patch.object(admin_service, "update_user_role") as update_role,
                    ):
                        response = self.client.request(method, url, headers=headers, **kwargs)
                    self.assertEqual((response.status_code, response.json()), (403, FORBIDDEN))
                    self.assertNotIn("www-authenticate", response.headers)
                    get_users.assert_not_called()
                    update_role.assert_not_called()

    def test_admin_passes(self):
        headers = self.login_as(make_user())
        with patch.object(admin_service, "get_admin_users", AsyncMock(return_value=[])):
            response = self.client.get(ADMIN_USERS, headers=headers)
        self.assertEqual((response.status_code, response.json()), (200, []))

    def test_role_is_read_from_db_on_every_request(self):
        # ADMIN일 때 받은 토큰이라도 DB에서 STAFF로 바뀌었으면 바로 403 (토큰에 role이 없음)
        headers = self.login_as(make_user(role="STAFF"))
        response = self.client.get(ADMIN_USERS, headers=headers)
        self.assertEqual((response.status_code, response.json()), (403, FORBIDDEN))


# ----- Schema -----
class RoleUpdateSchemaTests(unittest.TestCase):
    def test_accepts_uppercase_roles(self):
        for role in ("PENDING", "STAFF", "ADMIN"):
            with self.subTest(role=role):
                self.assertEqual(RoleUpdate(user_id=2, new_role=role).new_role, Role(role))

    def test_rejects_invalid_payloads(self):
        for payload in (
            {"user_id": 2, "new_role": "staff"},
            {"user_id": 2, "new_role": "OWNER"},
            {"user_id": 0, "new_role": "STAFF"},
            {"user_id": 2},
            {"new_role": "STAFF"},
            {"user_id": 2, "new_role": "STAFF", "email": "x@y.com"},
        ):
            with self.subTest(payload=payload):
                with self.assertRaises(ValidationError):
                    RoleUpdate.model_validate(payload)


# ----- Repository -----
class AdminRepositoryTests(unittest.IsolatedAsyncioTestCase):
    async def test_user_list_is_ordered_by_id(self):
        db = AsyncMock()
        db.execute.return_value = MagicMock()  # execute 결과(Result)는 동기 객체: scalars().all()
        await user_repository.get_users(db, "kim", Department.MEDICAL)
        sql = str(db.execute.await_args.args[0])
        self.assertIn("users.is_active IS", sql)       # 활성 회원만 (기존 조건 유지)
        self.assertIn("users.department =", sql)       # 부서 필터 (기존 조건 유지)
        self.assertTrue(sql.rstrip().endswith("ORDER BY users.id"))


# ----- Service -----
class AdminServiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_list_uses_existing_search_conditions(self):
        db = AsyncMock()
        users = [make_user(id=2)]
        with patch.object(admin_service.user_repository, "get_users", AsyncMock(return_value=users)) as get_users:
            result = await admin_service.get_admin_users(db, "kim", Department.DEV)
        self.assertIs(result, users)
        get_users.assert_awaited_once_with(db, "kim", Department.DEV)

    async def test_self_change_is_rejected_before_db(self):
        db = AsyncMock()
        with patch.object(admin_service.user_repository, "get_user_by_id") as get_user:
            with self.assertRaises(SelfRoleChangeError):
                await admin_service.update_user_role(db, make_user(id=1), 1, Role.STAFF)
        get_user.assert_not_called()
        db.commit.assert_not_awaited()

    async def test_missing_or_inactive_target_is_not_found(self):
        for target in (None, make_user(id=2, is_active=False)):
            with self.subTest(inactive=target is not None):
                db = AsyncMock()
                with (
                    patch.object(admin_service.user_repository, "get_user_by_id", AsyncMock(return_value=target)),
                    patch.object(admin_service.user_repository, "update_user") as update,
                ):
                    with self.assertRaises(UserNotFoundError):
                        await admin_service.update_user_role(db, make_user(), 2, Role.STAFF)
                update.assert_not_called()
                db.commit.assert_not_awaited()

    async def test_same_role_returns_target_without_saving(self):
        db, target = AsyncMock(), make_user(id=2, role=Role.STAFF)
        with (
            patch.object(admin_service.user_repository, "get_user_by_id", AsyncMock(return_value=target)),
            patch.object(admin_service.user_repository, "update_user") as update,
        ):
            result = await admin_service.update_user_role(db, make_user(), 2, Role.STAFF)
        self.assertIs(result, target)
        update.assert_not_called()
        db.commit.assert_not_awaited()

    async def test_changes_role_and_commits(self):
        for old, new in ((Role.PENDING, Role.STAFF), (Role.ADMIN, Role.STAFF), (Role.STAFF, Role.PENDING)):
            with self.subTest(old=old, new=new):
                db, target = AsyncMock(), make_user(id=2, role=old)
                updated = make_user(id=2, role=new)
                with (
                    patch.object(admin_service.user_repository, "get_user_by_id", AsyncMock(return_value=target)),
                    patch.object(admin_service.user_repository, "update_user", AsyncMock(return_value=updated)) as update,
                ):
                    result = await admin_service.update_user_role(db, make_user(), 2, new)
                self.assertIs(result, updated)
                update.assert_awaited_once_with(db, target, {"role": new})
                db.commit.assert_awaited_once()

    async def test_db_error_rolls_back_and_reraises(self):
        db = AsyncMock()
        db.commit.side_effect = OperationalError("UPDATE users", {}, Exception("down"))
        with (
            patch.object(admin_service.user_repository, "get_user_by_id",
                         AsyncMock(return_value=make_user(id=2, role=Role.PENDING))),
            patch.object(admin_service.user_repository, "update_user", AsyncMock()),
        ):
            with self.assertRaises(OperationalError):
                await admin_service.update_user_role(db, make_user(), 2, Role.STAFF)
        db.rollback.assert_awaited_once()


# ----- API (관리자로 로그인한 상태) -----
class AdminAPITests(APITestBase):
    def setUp(self):
        super().setUp()
        self.admin = make_user()
        self.headers = self.login_as(self.admin)

    def test_list_passes_query_and_department(self):
        users = [make_user(id=2, role="PENDING", email="kim@example.com")]
        with patch.object(admin_service, "get_admin_users", AsyncMock(return_value=users)) as get_users:
            response = self.client.get(
                ADMIN_USERS, params={"query": "kim", "department": "MEDICAL"}, headers=self.headers
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            set(response.json()[0]) >= {"id", "name", "email", "department", "phone_number", "role", "is_active"},
            True,
        )
        self.assertNotIn("hashed_password", response.json()[0])
        get_users.assert_awaited_once_with(self.db, "kim", Department.MEDICAL)

    def test_list_without_filters(self):
        with patch.object(admin_service, "get_admin_users", AsyncMock(return_value=[])) as get_users:
            response = self.client.get(ADMIN_USERS, headers=self.headers)
        self.assertEqual((response.status_code, response.json()), (200, []))
        get_users.assert_awaited_once_with(self.db, None, None)

    def test_list_rejects_old_department_values_and_empty_query(self):
        for params in ({"department": "medical team"}, {"department": "developer"}, {"query": ""}):
            with self.subTest(params=params):
                with patch.object(admin_service, "get_admin_users") as get_users:
                    response = self.client.get(ADMIN_USERS, params=params, headers=self.headers)
                self.assertEqual(response.status_code, 422)
                get_users.assert_not_called()

    def test_role_update_returns_user(self):
        updated = make_user(id=2, role="STAFF", email="kim@example.com")
        with patch.object(admin_service, "update_user_role", AsyncMock(return_value=updated)) as update:
            response = self.client.patch(
                ROLE_URL, json={"user_id": 2, "new_role": "STAFF"}, headers=self.headers
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual((response.json()["id"], response.json()["role"]), (2, "STAFF"))
        self.assertNotIn("hashed_password", response.json())
        update.assert_awaited_once_with(self.db, self.admin, 2, Role.STAFF)

    def test_role_update_business_errors(self):
        for error, status, body in (
            (SelfRoleChangeError(), 400, SELF_CHANGE),
            (UserNotFoundError(), 404, NOT_FOUND),
        ):
            with self.subTest(status=status):
                with patch.object(admin_service, "update_user_role", AsyncMock(side_effect=error)):
                    response = self.client.patch(
                        ROLE_URL, json={"user_id": 2, "new_role": "STAFF"}, headers=self.headers
                    )
                self.assertEqual((response.status_code, response.json()), (status, body))

    def test_role_update_validation(self):
        for payload in (
            {"user_id": 2, "new_role": "staff"},
            {"user_id": 2, "new_role": "STAFF", "extra": 1},
            {"user_id": 0, "new_role": "STAFF"},
            {},
        ):
            with self.subTest(payload=payload):
                with patch.object(admin_service, "update_user_role") as update:
                    response = self.client.patch(ROLE_URL, json=payload, headers=self.headers)
                self.assertEqual(response.status_code, 422)
                update.assert_not_called()



# ----- 기존 /users API 권한 (결정 11) -----
class ExistingUserRoutesTests(APITestBase):
    DETAIL_REQUESTS = (
        ("GET", f"{USERS}/2", "get_user", {}),
        ("PATCH", f"{USERS}/2", "update_user", {"json": {"name": "Updated"}}),
        ("DELETE", f"{USERS}/2", "delete_user", {}),
    )

    def test_detail_routes_need_token(self):
        for method, url, service_name, kwargs in self.DETAIL_REQUESTS:
            with self.subTest(method=method):
                with patch.object(user_service, service_name) as service:
                    response = self.client.request(method, url, **kwargs)
                self.assertEqual((response.status_code, response.json()), (401, INVALID_TOKEN))
                service.assert_not_called()

    def test_detail_routes_reject_non_admin(self):
        headers = self.login_as(make_user(role="STAFF"))
        for method, url, service_name, kwargs in self.DETAIL_REQUESTS:
            with self.subTest(method=method):
                with patch.object(user_service, service_name) as service:
                    response = self.client.request(method, url, headers=headers, **kwargs)
                self.assertEqual((response.status_code, response.json()), (403, FORBIDDEN))
                service.assert_not_called()

    def test_detail_routes_work_for_admin(self):
        headers = self.login_as(make_user())
        target = make_user(id=2, role="STAFF", email="kim@example.com")
        expected = {"GET": 200, "PATCH": 200, "DELETE": 204}
        for method, url, service_name, kwargs in self.DETAIL_REQUESTS:
            with self.subTest(method=method):
                result = None if method == "DELETE" else target
                with patch.object(user_service, service_name, AsyncMock(return_value=result)) as service:
                    response = self.client.request(method, url, headers=headers, **kwargs)
                self.assertEqual(response.status_code, expected[method])
                service.assert_awaited_once()

    def test_list_is_admin_only(self):
        # Stage 5 ⑥: 임시 로그인 제거와 함께 GET /users도 관리자 전용
        with patch.object(user_service, "get_users", AsyncMock(return_value=[])) as get_users:
            response = self.client.get(USERS)
            self.assertEqual((response.status_code, response.json()), (401, INVALID_TOKEN))

            for role in ("STAFF", "PENDING"):
                with self.subTest(role=role):
                    headers = self.login_as(make_user(role=role))
                    response = self.client.get(USERS, headers=headers)
                    self.assertEqual((response.status_code, response.json()), (403, FORBIDDEN))
            get_users.assert_not_called()

            headers = self.login_as(make_user())
            response = self.client.get(USERS, headers=headers)
        self.assertEqual((response.status_code, response.json()), (200, []))
        get_users.assert_awaited_once()

    def test_signup_stays_public(self):

        signup = {
            "email": "new@example.com", "password": "Example-123", "name": "New User",
            "phone_number": "010-0000-0002", "gender": "M", "department": "MEDICAL",
        }
        created = make_user(id=3, role="PENDING", email=signup["email"])
        with patch.object(user_service, "create_user", AsyncMock(return_value=created)):
            response = self.client.post(USERS, json=signup)
        self.assertEqual(response.status_code, 201)


if __name__ == "__main__":
    unittest.main()
