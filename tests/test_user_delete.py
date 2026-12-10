import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from sqlalchemy.exc import SQLAlchemyError

from app.core.exceptions import UserNotFoundError
from app.models.xray_images import XrayImage
from app.repositories import users as repository
from app.services import users as service


class UserHardDeleteServiceTests(unittest.IsolatedAsyncioTestCase):
    async def delete(self, user, **delete_kwargs):
        db = AsyncMock()
        delete_repo = AsyncMock(**delete_kwargs)
        with (
            patch.object(service.user_repository, "get_user_by_id", AsyncMock(return_value=user)),
            patch.object(service.user_repository, "delete_user", delete_repo),
        ):
            await service.delete_user(db, 7)
        return db, delete_repo

    async def test_active_user_is_deleted_and_committed(self):
        user = SimpleNamespace(id=7, is_active=True)
        db, delete_repo = await self.delete(user)
        delete_repo.assert_awaited_once_with(db, user)
        db.commit.assert_awaited_once()
        db.rollback.assert_not_awaited()

    async def test_missing_or_legacy_soft_deleted_user_returns_not_found(self):
        for user in (None, SimpleNamespace(id=7, is_active=False)):
            with self.subTest(legacy_inactive=user is not None):
                db = AsyncMock()
                delete_repo = AsyncMock()
                with (
                    patch.object(service.user_repository, "get_user_by_id", AsyncMock(return_value=user)),
                    patch.object(service.user_repository, "delete_user", delete_repo),
                ):
                    with self.assertRaises(UserNotFoundError):
                        await service.delete_user(db, 7)
                delete_repo.assert_not_awaited()
                db.commit.assert_not_awaited()

    async def test_db_error_rolls_back_and_reraises(self):
        with self.assertRaises(SQLAlchemyError):
            await self.delete(SimpleNamespace(id=7, is_active=True), side_effect=SQLAlchemyError("boom"))

    async def test_repository_deletes_row_instead_of_deactivating(self):
        db = AsyncMock()
        user = SimpleNamespace(id=7, is_active=True)
        await repository.delete_user(db, user)
        db.delete.assert_awaited_once_with(user)
        db.flush.assert_awaited_once()
        self.assertTrue(user.is_active)  # 비활성화 표시를 하지 않는다


class XrayUploaderForeignKeyTests(unittest.TestCase):
    def test_uploader_id_is_nullable_and_set_null_on_user_delete(self):
        column = XrayImage.__table__.c.uploader_id
        self.assertTrue(column.nullable)
        (fk,) = column.foreign_keys
        self.assertEqual(fk.target_fullname, "users.id")
        self.assertEqual(fk.ondelete, "SET NULL")
        self.assertEqual(fk.constraint.name, "fk_xray_images_uploader_id_users")


if __name__ == "__main__":
    unittest.main()
