import unittest
from datetime import datetime, timedelta, timezone

import jwt

from app.core.config import settings
from app.core.exceptions import InvalidTokenError
from app.core.security import (
    ACCESS_TOKEN_TYPE,
    REFRESH_TOKEN_TYPE,
    _create_token,
    create_access_token,
    create_refresh_token,
    decode_token,
)


def encode(payload, key=None):
    return jwt.encode(payload, key or settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def future(minutes=5):
    return datetime.now(timezone.utc) + timedelta(minutes=minutes)


class AuthTokenTests(unittest.TestCase):
    def test_access_token_round_trip(self):
        token = create_access_token(7)
        self.assertEqual(decode_token(token, ACCESS_TOKEN_TYPE), 7)

    def test_refresh_token_round_trip(self):
        token = create_refresh_token(7)
        self.assertEqual(decode_token(token, REFRESH_TOKEN_TYPE), 7)

    def test_payload_has_only_sub_exp_type(self):
        payload = jwt.decode(
            create_access_token(7), settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM]
        )
        self.assertEqual(set(payload), {"sub", "exp", "type"})
        self.assertEqual(payload["sub"], "7")

    def test_expire_times(self):
        for create, expected in (
            (create_access_token, timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)),
            (create_refresh_token, timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)),
        ):
            with self.subTest(create=create.__name__):
                before = datetime.now(timezone.utc)
                payload = jwt.decode(
                    create(1), settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM]
                )
                remaining = datetime.fromtimestamp(payload["exp"], timezone.utc) - before
                self.assertAlmostEqual(remaining.total_seconds(), expected.total_seconds(), delta=5)

    def test_wrong_type_rejected(self):
        with self.assertRaises(InvalidTokenError):
            decode_token(create_refresh_token(7), ACCESS_TOKEN_TYPE)
        with self.assertRaises(InvalidTokenError):
            decode_token(create_access_token(7), REFRESH_TOKEN_TYPE)

    def test_expired_token_rejected(self):
        token = _create_token(7, ACCESS_TOKEN_TYPE, timedelta(seconds=-1))
        with self.assertRaises(InvalidTokenError):
            decode_token(token, ACCESS_TOKEN_TYPE)

    def test_wrong_key_rejected(self):
        token = encode({"sub": "7", "exp": future(), "type": ACCESS_TOKEN_TYPE}, key="x" * 64)
        with self.assertRaises(InvalidTokenError):
            decode_token(token, ACCESS_TOKEN_TYPE)

    def test_tampered_or_garbage_rejected(self):
        # 7번 회원 토큰의 payload만 8번 회원 것으로 바꿔치기 → 서명 불일치
        header, _, signature = create_access_token(7).split(".")
        other_payload = create_access_token(8).split(".")[1]
        tampered = f"{header}.{other_payload}.{signature}"
        for bad in (tampered, "abc", ""):
            with self.subTest(token=bad[:10]):
                with self.assertRaises(InvalidTokenError):
                    decode_token(bad, ACCESS_TOKEN_TYPE)

    def test_missing_claims_rejected(self):
        full = {"sub": "7", "exp": future(), "type": ACCESS_TOKEN_TYPE}
        for claim in full:
            with self.subTest(missing=claim):
                payload = {k: v for k, v in full.items() if k != claim}
                with self.assertRaises(InvalidTokenError):
                    decode_token(encode(payload), ACCESS_TOKEN_TYPE)

    def test_invalid_sub_rejected(self):
        for sub in ("abc", "-1", "", "1.5"):
            with self.subTest(sub=sub):
                token = encode({"sub": sub, "exp": future(), "type": ACCESS_TOKEN_TYPE})
                with self.assertRaises(InvalidTokenError):
                    decode_token(token, ACCESS_TOKEN_TYPE)


if __name__ == "__main__":
    unittest.main()
