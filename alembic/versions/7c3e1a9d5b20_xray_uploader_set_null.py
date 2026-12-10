"""xray_images.uploader_id: 회원 삭제 시 NULL (ON DELETE SET NULL)

Stage 5 ②-0: 회원 탈퇴를 Soft Delete에서 실제 삭제로 바꾸기 위한 변경.
X-Ray를 올린 회원도 삭제할 수 있도록 uploader_id를 NULL 허용으로 바꾸고,
회원이 삭제되면 DB가 uploader_id를 NULL로 바꾸게 한다. 환자 X-Ray와 진료기록은 남는다.
근거: docs/stage5_auth/02_내정보_탈퇴_설계.md §3-1 (공식 ERD의 NOT NULL에서 벗어나는 설계 예외)

Revision ID: 7c3e1a9d5b20
Revises: 2e8404b01b74
Create Date: 2026-12-10 17:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '7c3e1a9d5b20'
down_revision: Union[str, Sequence[str], None] = '2e8404b01b74'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


FK_NAME = "fk_xray_images_uploader_id_users"


def _uploader_fk_names() -> list[str]:
    """xray_images.uploader_id → users.id FK의 실제 이름 목록.

    초기 revision(2e8404b01b74)이 FK를 이름 없이 만들어 MySQL이 자동 이름(xray_images_ibfk_N)을 붙였다.
    팀원 DB마다 번호가 같다고 보장할 수 없어 이름을 직접 적지 않고 DB에서 찾는다.
    """
    inspector = sa.inspect(op.get_bind())
    return [
        fk["name"]
        for fk in inspector.get_foreign_keys("xray_images")
        if fk["referred_table"] == "users" and fk["constrained_columns"] == ["uploader_id"]
    ]


def upgrade() -> None:
    """Upgrade schema."""
    # 1. 기존 FK 삭제 (이름은 DB에서 조회)
    for name in _uploader_fk_names():
        op.drop_constraint(name, "xray_images", type_="foreignkey")

    # 2. uploader_id를 NULL 허용으로
    op.alter_column(
        "xray_images",
        "uploader_id",
        existing_type=sa.Integer(),
        nullable=True,
    )

    # 3. 이름을 붙여 FK 다시 만들기: 회원이 삭제되면 uploader_id를 NULL로
    op.create_foreign_key(
        FK_NAME,
        "xray_images",
        "users",
        ["uploader_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    """Downgrade schema."""
    # 회원 삭제로 uploader_id가 NULL이 된 행이 있으면 NOT NULL로 되돌릴 수 없다.
    null_count = op.get_bind().execute(
        sa.text("SELECT COUNT(*) FROM xray_images WHERE uploader_id IS NULL")
    ).scalar()
    if null_count:
        raise RuntimeError(
            f"xray_images.uploader_id가 NULL인 행이 {null_count}개 있어 되돌릴 수 없습니다. "
            "업로더를 채우거나 해당 행을 정리한 뒤 다시 실행하세요."
        )

    for name in _uploader_fk_names():
        op.drop_constraint(name, "xray_images", type_="foreignkey")

    op.alter_column(
        "xray_images",
        "uploader_id",
        existing_type=sa.Integer(),
        nullable=False,
    )

    # 초기 revision과 같은 동작(삭제 규칙 없음). 이름은 붙여 둔다.
    op.create_foreign_key(
        FK_NAME,
        "xray_images",
        "users",
        ["uploader_id"],
        ["id"],
    )
