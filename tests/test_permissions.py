# Stage 5 ⑤ 환자·진료기록·AI 예측 권한 테스트 (담당: 문지윤)
# 401(토큰 없음) / 403(PENDING, 의료인 아님) / 허용, uploader_id = 로그인 사용자, 부서 변경 시 PENDING
import json
import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.core import auth
from app.core.db.databases import async_engine, async_get_db
from app.core.exceptions import MedicalRecordNotFoundError
from app.core.security import create_access_token
from app.main import app
from app.models.users import Role
from app.schemas.users import MyInfoUpdate
from app.services import ai_analysis_results as ai_analysis_service
from app.services import me as me_service
from app.services import medical_records as medical_record_service
from app.services import patients as patient_service


FORBIDDEN = {"detail": "권한이 없습니다."}
INVALID_TOKEN = {"detail": "인증 정보가 유효하지 않습니다."}

PATIENT = {
    "id": 1, "name": "홍길동", "age": 30, "gender": "M", "phone_number": "01012345678",
    "created_at": datetime(2026, 12, 11), "updated_at": None,
}
RECORD = {
    "id": 1, "patient_id": 1, "chart_number": "C-001", "symptoms": "기침",
    "xray_image_url": None, "created_at": datetime(2026, 12, 11),
}


def record_form(**extra):
    """진료기록 등록 multipart 요청 (호출할 때마다 새로 만든다)"""
    return {
        "data": {"patient_id": "1", "chart_number": "C-001", "symptoms": "기침", **extra},
        "files": {"xray_image": ("xray.png", b"fake-image", "image/png")},
    }


# (이름, method, url, 요청 kwargs 생성 함수, 패치할 service, 함수 이름, mock 설정, 허용 시 기대 상태 코드)
MEDICAL_ONLY = (
    ("환자 등록", "POST", "/api/v1/patients",
     lambda: {"json": {"name": "홍길동", "age": 30, "gender": "M", "phone_number": "01012345678"}},
     patient_service, "create_patient", {"return_value": PATIENT}, 201),
    ("진료기록 등록", "POST", "/api/v1/medical-records", record_form,
     medical_record_service, "create_medical_record", {"return_value": RECORD}, 201),
)
STAFF_APIS = (
    ("환자 목록", "GET", "/api/v1/patients", dict,
     patient_service, "get_patients", {"return_value": []}, 200),
    ("환자 상세", "GET", "/api/v1/patients/1", dict,
     patient_service, "get_patient", {"return_value": PATIENT}, 200),
    ("환자 수정", "PATCH", "/api/v1/patients/1", lambda: {"json": {"name": "김철수"}},
     patient_service, "update_patient", {"return_value": PATIENT}, 200),
    ("환자 삭제", "DELETE", "/api/v1/patients/1", dict,
     patient_service, "delete_patient", {"return_value": None}, 204),
    ("진료기록 목록", "GET", "/api/v1/patients/1/medical-records", dict,
     medical_record_service, "get_patient_medical_records", {"return_value": []}, 200),
    ("진료기록 상세", "GET", "/api/v1/medical-records/1", dict,
     medical_record_service, "get_medical_record", {"return_value": RECORD}, 200),
    # 예측 실행은 모델을 돌리지 않도록 404 경로로 확인 (권한 통과 후 service까지 왔다는 뜻)
    ("AI 예측 실행", "POST", "/api/v1/medical-records/1/predict", dict,
     ai_analysis_service, "predict", {"side_effect": MedicalRecordNotFoundError()}, 404),
    ("AI 예측 결과 목록", "GET", "/api/v1/medical-records/1/analyses", dict,
     ai_analysis_service, "list_by_record", {"return_value": []}, 200),
)
ALL_APIS = MEDICAL_ONLY + STAFF_APIS


def make_user(**overrides):
    values = {
        "id": 7, "email": "staff@example.com", "name": "Staff User",
        "phone_number": "010-0000-0007", "gender": "F", "department": "MEDICAL",
        "role": "STAFF", "is_active": True, "created_at": datetime(2026, 12, 11),
        "updated_at": None, "hashed_password": "mock-hash",
    }
    return SimpleNamespace(**(values | overrides))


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
        return {"Authorization": f"Bearer {create_access_token(user.id)}"}

    def call(self, api, headers=None):
        """service를 mock으로 바꾸고 API를 호출한다. (응답, service mock) 반환"""
        name, method, url, make_kwargs, service, func, mock_kwargs, _ = api
        with patch.object(service, func, AsyncMock(**mock_kwargs)) as mock:
            response = self.client.request(method, url, headers=headers, **make_kwargs())
        return response, mock

    def assert_allowed(self, apis, headers, label):
        for api in apis:
            with self.subTest(user=label, api=api[0]):
                response, mock = self.call(api, headers)
                self.assertEqual(response.status_code, api[-1], response.text)
                mock.assert_awaited_once()

    def assert_forbidden(self, apis, headers, label):
        for api in apis:
            with self.subTest(user=label, api=api[0]):
                response, mock = self.call(api, headers)
                self.assertEqual((response.status_code, response.json()), (403, FORBIDDEN))
                self.assertNotIn("www-authenticate", response.headers)
                mock.assert_not_called()


# ----- 권한표 (설계 5장) -----
class PermissionTests(APITestBase):
    def test_missing_token_is_401_for_all_ten_apis(self):
        for api in ALL_APIS:
            with self.subTest(api=api[0]):
                response, mock = self.call(api)
                self.assertEqual((response.status_code, response.json()), (401, INVALID_TOKEN))
                self.assertEqual(response.headers["www-authenticate"], "Bearer")
                mock.assert_not_called()

    def test_pending_is_403_for_all_ten_apis(self):
        for department in ("MEDICAL", "DEV"):
            headers = self.login_as(make_user(role="PENDING", department=department))
            self.assert_forbidden(ALL_APIS, headers, f"PENDING/{department}")

    def test_non_medical_staff_is_403_on_medical_only_apis(self):
        for department in ("DEV", "RESEARCH"):
            headers = self.login_as(make_user(department=department))
            self.assert_forbidden(MEDICAL_ONLY, headers, f"STAFF/{department}")

    def test_non_medical_staff_can_use_staff_apis(self):
        for department in ("DEV", "RESEARCH"):
            headers = self.login_as(make_user(department=department))
            self.assert_allowed(STAFF_APIS, headers, f"STAFF/{department}")

    def test_medical_staff_can_use_all_ten_apis(self):
        headers = self.login_as(make_user(department="MEDICAL"))
        self.assert_allowed(ALL_APIS, headers, "STAFF/MEDICAL")

    def test_admin_can_use_all_ten_apis_regardless_of_department(self):
        for department in ("MEDICAL", "DEV", "RESEARCH"):
            headers = self.login_as(make_user(id=8, role="ADMIN", department=department))
            self.assert_allowed(ALL_APIS, headers, f"ADMIN/{department}")


# ----- uploader_id (설계 6-3) -----
class UploaderTests(APITestBase):
    def test_record_create_saves_login_user_as_uploader_and_ignores_form_value(self):
        headers = self.login_as(make_user(id=7))
        with patch.object(
            medical_record_service, "create_medical_record", AsyncMock(return_value=RECORD)
        ) as create:
            response = self.client.post(
                "/api/v1/medical-records", headers=headers, **record_form(uploader_id="999")
            )
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(create.await_args.kwargs["uploader_id"], 7)

    def test_openapi_has_no_uploader_id_field(self):
        self.assertNotIn('"uploader_id"', json.dumps(app.openapi()))


# ----- 부서 변경 시 PENDING (설계 6-4) -----
class DepartmentChangeTests(unittest.IsolatedAsyncioTestCase):
    async def update(self, user, **payload):
        db = AsyncMock()
        with (
            patch.object(me_service.user_repository, "get_user_by_phone_number", AsyncMock(return_value=None)),
            patch.object(me_service.user_repository, "update_user", AsyncMock(return_value=user)) as update,
        ):
            await me_service.update_my_info(db, user, MyInfoUpdate(**payload))
        (_, _, updates), _ = update.await_args
        db.commit.assert_awaited_once()
        return updates

    async def test_staff_department_change_resets_role_to_pending(self):
        for new_department in ("DEV", "RESEARCH"):
            with self.subTest(new_department=new_department):
                updates = await self.update(make_user(department="MEDICAL"), department=new_department)
                self.assertEqual(updates["role"], Role.PENDING)

    async def test_same_department_with_phone_keeps_role(self):
        # 프론트는 휴대폰만 고쳐도 현재 부서를 함께 보낸다
        updates = await self.update(
            make_user(department="MEDICAL"), department="MEDICAL", phone_number="010-1111-2222"
        )
        self.assertNotIn("role", updates)

    async def test_phone_only_keeps_role(self):
        updates = await self.update(make_user(), phone_number="010-1111-2222")
        self.assertNotIn("role", updates)

    async def test_admin_and_pending_department_change_keep_role(self):
        for role in ("ADMIN", "PENDING"):
            with self.subTest(role=role):
                updates = await self.update(make_user(role=role, department="DEV"), department="MEDICAL")
                self.assertEqual(updates, {"department": "MEDICAL"})


if __name__ == "__main__":
    unittest.main()
