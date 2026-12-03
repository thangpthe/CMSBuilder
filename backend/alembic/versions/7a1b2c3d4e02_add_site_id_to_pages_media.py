"""add site_id to pages and media

Revision ID: 7a1b2c3d4e02
Revises: 7a1b2c3d4e01
Create Date: 2026-12-03 21:41:00.000000

"""
from typing import Sequence, Union

from alembic import context, op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "7a1b2c3d4e02"
down_revision: Union[str, Sequence[str], None] = "7a1b2c3d4e01"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("pages", sa.Column("site_id", sa.Integer(), nullable=True))
    op.add_column("media", sa.Column("site_id", sa.Integer(), nullable=True))

    # Backfill site_id from each owner's default site
    op.execute(
        sa.text(
            """
            UPDATE pages p
            SET site_id = (
                SELECT s.id FROM sites s
                WHERE s.owner_id = p.owner_id
                ORDER BY s.id ASC
                LIMIT 1
            )
            WHERE p.site_id IS NULL;
            """
        )
    )
    op.execute(
        sa.text(
            """
            UPDATE media m
            SET site_id = (
                SELECT s.id FROM sites s
                WHERE s.owner_id = m.owner_id
                ORDER BY s.id ASC
                LIMIT 1
            )
            WHERE m.site_id IS NULL;
            """
        )
    )

    # Verify backfill completeness before enforcing NOT NULL (online mode)
    if not context.is_offline_mode():
        conn = op.get_bind()
        null_pages = conn.execute(sa.text("SELECT COUNT(*) FROM pages WHERE site_id IS NULL")).scalar_one()
        null_media = conn.execute(sa.text("SELECT COUNT(*) FROM media WHERE site_id IS NULL")).scalar_one()
        if null_pages > 0 or null_media > 0:
            raise RuntimeError(
                f"Backfill failed: {null_pages} pages and {null_media} media rows still have NULL site_id."
            )

    op.alter_column("pages", "site_id", existing_type=sa.Integer(), nullable=False)
    op.alter_column("media", "site_id", existing_type=sa.Integer(), nullable=False)

    # Allow legacy owner_id to be nullable during Stage A while keeping the columns intact
    op.alter_column("pages", "owner_id", existing_type=sa.Integer(), nullable=True)
    op.alter_column("media", "owner_id", existing_type=sa.Integer(), nullable=True)

    op.create_foreign_key(
        "fk_pages_site_id",
        "pages",
        "sites",
        ["site_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_media_site_id",
        "media",
        "sites",
        ["site_id"],
        ["id"],
        ondelete="CASCADE",
    )

    # Upgrade media.size_bytes to BIGINT and enforce positive byte count
    op.alter_column(
        "media",
        "size_bytes",
        existing_type=sa.Integer(),
        type_=sa.BigInteger(),
        existing_nullable=False,
    )
    op.create_check_constraint(
        "ck_media_size_bytes_positive",
        "media",
        "size_bytes > 0",
    )

    # Composite unique keys for downstream composite FKs
    op.create_unique_constraint("uq_pages_id_site_id", "pages", ["id", "site_id"])
    op.create_unique_constraint("uq_media_id_site_id", "media", ["id", "site_id"])

    op.create_index(
        "ix_pages_site_created_id",
        "pages",
        ["site_id", sa.text("created_at DESC"), sa.text("id DESC")],
        unique=False,
    )
    op.create_index(
        "ix_media_site_created_id",
        "media",
        ["site_id", sa.text("created_at DESC"), sa.text("id DESC")],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_media_site_created_id", table_name="media")
    op.drop_index("ix_pages_site_created_id", table_name="pages")
    op.drop_constraint("uq_media_id_site_id", "media", type_="unique")
    op.drop_constraint("uq_pages_id_site_id", "pages", type_="unique")
    op.drop_constraint("ck_media_size_bytes_positive", "media", type_="check")
    op.alter_column(
        "media",
        "size_bytes",
        existing_type=sa.BigInteger(),
        type_=sa.Integer(),
        existing_nullable=False,
    )
    op.drop_constraint("fk_media_site_id", "media", type_="foreignkey")
    op.drop_constraint("fk_pages_site_id", "pages", type_="foreignkey")
    op.execute(
        sa.text(
            """
            UPDATE pages p SET owner_id = s.owner_id
            FROM sites s WHERE s.id = p.site_id AND p.owner_id IS NULL;
            """
        )
    )
    op.execute(
        sa.text(
            """
            UPDATE media m SET owner_id = s.owner_id
            FROM sites s WHERE s.id = m.site_id AND m.owner_id IS NULL;
            """
        )
    )
    op.alter_column("media", "owner_id", existing_type=sa.Integer(), nullable=False)
    op.alter_column("pages", "owner_id", existing_type=sa.Integer(), nullable=False)
    op.drop_column("media", "site_id")
    op.drop_column("pages", "site_id")
