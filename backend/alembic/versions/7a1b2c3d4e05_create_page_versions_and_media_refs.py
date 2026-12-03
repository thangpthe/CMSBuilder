"""create page_versions and page_version_media tables

Revision ID: 7a1b2c3d4e05
Revises: 7a1b2c3d4e04
Create Date: 2026-12-03 21:44:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "7a1b2c3d4e05"
down_revision: Union[str, Sequence[str], None] = "7a1b2c3d4e04"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "page_versions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("page_id", sa.Integer(), nullable=False),
        sa.Column("site_id", sa.Integer(), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("slug", sa.String(length=255), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("restore_of_version_id", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["page_id", "site_id"],
            ["pages.id", "pages.site_id"],
            ondelete="CASCADE",
            name="fk_page_versions_page_site",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "page_id",
            "version_number",
            name="uq_page_versions_page_version",
        ),
        sa.UniqueConstraint(
            "id",
            "site_id",
            name="uq_page_versions_id_site_id",
        ),
        sa.UniqueConstraint(
            "id",
            "page_id",
            name="uq_page_versions_id_page_id",
        ),
        sa.CheckConstraint(
            "version_number > 0",
            name="ck_page_versions_version_number",
        ),
        sa.CheckConstraint(
            "status IN ('draft', 'published')",
            name="ck_page_versions_status",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(snapshot) = 'object'",
            name="ck_page_versions_snapshot_object",
        ),
    )
    op.create_foreign_key(
        "fk_page_versions_restore_same_page",
        "page_versions",
        "page_versions",
        ["restore_of_version_id", "page_id"],
        ["id", "page_id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_page_versions_id", "page_versions", ["id"], unique=False)
    op.create_index(
        "ix_page_versions_page_created",
        "page_versions",
        ["page_id", sa.text("created_at DESC")],
        unique=False,
    )

    op.create_table(
        "page_version_media",
        sa.Column("version_id", sa.Integer(), nullable=False),
        sa.Column("media_id", sa.Integer(), nullable=False),
        sa.Column("site_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["version_id", "site_id"],
            ["page_versions.id", "page_versions.site_id"],
            ondelete="CASCADE",
            name="fk_pvm_version_site",
        ),
        sa.ForeignKeyConstraint(
            ["media_id", "site_id"],
            ["media.id", "media.site_id"],
            ondelete="RESTRICT",
            name="fk_pvm_media_site",
        ),
        sa.PrimaryKeyConstraint("version_id", "media_id"),
    )
    op.create_index(
        "ix_page_version_media_media_id",
        "page_version_media",
        ["media_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_page_version_media_media_id", table_name="page_version_media")
    op.drop_table("page_version_media")
    op.drop_index("ix_page_versions_page_created", table_name="page_versions")
    op.drop_index("ix_page_versions_id", table_name="page_versions")
    op.drop_constraint("fk_page_versions_restore_same_page", "page_versions", type_="foreignkey")
    op.drop_table("page_versions")
