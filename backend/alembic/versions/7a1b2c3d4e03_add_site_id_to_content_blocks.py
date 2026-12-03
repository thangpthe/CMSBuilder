"""add site_id to content_blocks with composite FKs

Revision ID: 7a1b2c3d4e03
Revises: 7a1b2c3d4e02
Create Date: 2026-12-03 21:42:00.000000

"""
from typing import Sequence, Union

from alembic import context, op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "7a1b2c3d4e03"
down_revision: Union[str, Sequence[str], None] = "7a1b2c3d4e02"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("content_blocks", sa.Column("site_id", sa.Integer(), nullable=True))

    op.execute(
        sa.text(
            """
            UPDATE content_blocks cb
            SET site_id = p.site_id
            FROM pages p
            WHERE cb.page_id = p.id AND cb.site_id IS NULL;
            """
        )
    )

    if not context.is_offline_mode():
        conn = op.get_bind()
        null_blocks = conn.execute(
            sa.text("SELECT COUNT(*) FROM content_blocks WHERE site_id IS NULL")
        ).scalar_one()
        if null_blocks > 0:
            raise RuntimeError(f"Backfill failed: {null_blocks} content_blocks have NULL site_id.")

        cross_site_media = conn.execute(
            sa.text(
                """
                SELECT COUNT(*)
                FROM content_blocks cb
                JOIN media m ON m.id = cb.media_id
                WHERE cb.media_id IS NOT NULL AND cb.site_id <> m.site_id;
                """
            )
        ).scalar_one()
        if cross_site_media > 0:
            raise RuntimeError(
                f"Data integrity violation: {cross_site_media} content_blocks reference media from a different site."
            )

    op.alter_column("content_blocks", "site_id", existing_type=sa.Integer(), nullable=False)

    # Drop legacy single-column FKs on content_blocks
    if not context.is_offline_mode():
        inspector = sa.inspect(op.get_bind())
        for fk in inspector.get_foreign_keys("content_blocks"):
            if fk.get("name"):
                op.drop_constraint(fk["name"], "content_blocks", type_="foreignkey")
    else:
        op.drop_constraint("content_blocks_page_id_fkey", "content_blocks", type_="foreignkey")
        op.drop_constraint("content_blocks_media_id_fkey", "content_blocks", type_="foreignkey")

    op.create_foreign_key(
        "fk_content_blocks_page_site",
        "content_blocks",
        "pages",
        ["page_id", "site_id"],
        ["id", "site_id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_content_blocks_media_site",
        "content_blocks",
        "media",
        ["media_id", "site_id"],
        ["id", "site_id"],
        ondelete="RESTRICT",
    )

    op.create_index(
        "ix_content_blocks_page_order_id",
        "content_blocks",
        ["page_id", "order_index", "id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_content_blocks_page_order_id", table_name="content_blocks")
    op.drop_constraint("fk_content_blocks_media_site", "content_blocks", type_="foreignkey")
    op.drop_constraint("fk_content_blocks_page_site", "content_blocks", type_="foreignkey")

    op.create_foreign_key(
        "content_blocks_page_id_fkey",
        "content_blocks",
        "pages",
        ["page_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "content_blocks_media_id_fkey",
        "content_blocks",
        "media",
        ["media_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.drop_column("content_blocks", "site_id")
