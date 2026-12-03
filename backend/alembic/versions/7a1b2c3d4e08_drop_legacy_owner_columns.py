"""drop legacy owner_id columns from pages and media

Revision ID: 7a1b2c3d4e08
Revises: 7a1b2c3d4e07
Create Date: 2026-12-03 21:47:00.000000

"""
from typing import Sequence, Union

from alembic import context, op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "7a1b2c3d4e08"
down_revision: Union[str, Sequence[str], None] = "7a1b2c3d4e07"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    if not context.is_offline_mode():
        conn = op.get_bind()
        inspector = sa.inspect(conn)

        # Drop pages.owner_id FK, index, and column
        for fk in inspector.get_foreign_keys("pages"):
            if "owner_id" in fk.get("constrained_columns", []) and fk.get("name"):
                op.drop_constraint(fk["name"], "pages", type_="foreignkey")
        pages_indexes = {idx["name"] for idx in inspector.get_indexes("pages")}
        if "ix_pages_owner_id" in pages_indexes:
            op.drop_index("ix_pages_owner_id", table_name="pages")
    else:
        op.drop_constraint("pages_owner_id_fkey", "pages", type_="foreignkey")
        op.drop_index("ix_pages_owner_id", table_name="pages")
    op.drop_column("pages", "owner_id")

    if not context.is_offline_mode():
        inspector = sa.inspect(op.get_bind())
        # Drop media.owner_id FK, index, and column
        for fk in inspector.get_foreign_keys("media"):
            if "owner_id" in fk.get("constrained_columns", []) and fk.get("name"):
                op.drop_constraint(fk["name"], "media", type_="foreignkey")
        media_indexes = {idx["name"] for idx in inspector.get_indexes("media")}
        if "ix_media_owner_id" in media_indexes:
            op.drop_index("ix_media_owner_id", table_name="media")
    else:
        op.drop_constraint("media_owner_id_fkey", "media", type_="foreignkey")
        op.drop_index("ix_media_owner_id", table_name="media")
    op.drop_column("media", "owner_id")


def downgrade() -> None:
    op.add_column("media", sa.Column("owner_id", sa.Integer(), nullable=True))
    op.add_column("pages", sa.Column("owner_id", sa.Integer(), nullable=True))

    op.execute(
        sa.text(
            """
            UPDATE media m
            SET owner_id = s.owner_id
            FROM sites s
            WHERE s.id = m.site_id;
            """
        )
    )
    op.execute(
        sa.text(
            """
            UPDATE pages p
            SET owner_id = s.owner_id
            FROM sites s
            WHERE s.id = p.site_id;
            """
        )
    )

    op.alter_column("media", "owner_id", existing_type=sa.Integer(), nullable=False)
    op.alter_column("pages", "owner_id", existing_type=sa.Integer(), nullable=False)

    op.create_foreign_key("media_owner_id_fkey", "media", "users", ["owner_id"], ["id"])
    op.create_foreign_key("pages_owner_id_fkey", "pages", "users", ["owner_id"], ["id"])
    op.create_index("ix_media_owner_id", "media", ["owner_id"], unique=False)
    op.create_index("ix_pages_owner_id", "pages", ["owner_id"], unique=False)
