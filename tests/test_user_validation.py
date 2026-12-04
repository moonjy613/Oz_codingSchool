import unittest

from pydantic import ValidationError

from app.schemas.users import UserCreate, UserUpdate


VALID_USER = {
    "email": "day05@example.com",
    "name": "Test User",
    "password": "Example-123",
    "phone_number": "010-0000-1234",
    "gender": "F",
    "department": "DEV",
}


class UserValidationTests(unittest.TestCase):
    def assert_shared_rule(self, field, cases):
        for value, valid in cases:
            for schema in (UserCreate, UserUpdate):
                with self.subTest(schema=schema.__name__, field=field, valid=valid):
                    payload = VALID_USER | {field: value} if schema is UserCreate else {field: value}
                    if valid:
                        self.assertEqual(getattr(schema.model_validate(payload), field), value)
                    else:
                        with self.assertRaises(ValidationError):
                            schema.model_validate(payload)

    def test_password_rules_match(self):
        self.assert_shared_rule("password", [
            ("Example-123", True), ("a" * 7, False), ("a" * 8, True),
            ("a" * 128, True), ("a" * 129, False), (" " * 8, False),
        ])

    def test_phone_rules_match(self):
        self.assert_shared_rule("phone_number", [
            ("010-0000-1234", True), ("0", True), ("", False),
            ("1" * 20, True), ("1" * 21, False), ("010-abcd", False),
            ("010 1234", False),
        ])

    def test_patch_omits_unset_values(self):
        self.assertEqual(
            UserUpdate(name="Updated").model_dump(exclude_unset=True),
            {"name": "Updated"},
        )

    def test_patch_rejects_explicit_null_and_empty_body(self):
        for payload in ({}, {"name": "Updated", "password": None}, {"phone_number": None}):
            with self.subTest(fields=tuple(payload)):
                with self.assertRaises(ValidationError):
                    UserUpdate.model_validate(payload)
