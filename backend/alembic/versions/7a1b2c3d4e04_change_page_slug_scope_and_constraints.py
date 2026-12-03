"""change page slug scope to per-site and enforce constraints

Revision ID: 7a1b2c3d4e04
Revises: 7a1b2c3d4e03
Create Date: 2026-12-03 21:43:00.000000

"""
from typing import Sequence, Union

from alembic import context, op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "7a1b2c3d4e04"
down_revision: Union[str, Sequence[str], None] = "7a1b2c3d4e03"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    if not context.is_offline_mode():
        conn = op.get_bind()
        inspector = sa.inspect(conn)

        # Drop old global unique index on pages.slug if present
        existing_indexes = {idx["name"] for idx in inspector.get_indexes("pages")}
        if "ix_pages_slug" in existing_indexes:
            op.drop_index("ix_pages_slug", table_name="pages")

        existing_uniques = {uc["name"] for uc in inspector.get_unique_constraints("pages")}
        for uc_name in existing_uniques:
            if "slug" in uc_name and uc_name != "uq_pages_site_slug":
                op.drop_constraint(uc_name, "pages", type_="unique")
    else:
        op.drop_index("ix_pages_slug", table_name="pages")

    op.create_unique_constraint("uq_pages_site_slug", "pages", ["site_id", "slug"])
    op.create_check_constraint(
        "ck_pages_published_at",
        "pages",
        "status <> 'published' OR published_at IS NOT NULL",
    )

    op.create_check_constraint(
        "ck_content_blocks_type_payload",
        "content_blocks",
        "(type = 'text' AND media_id IS NULL AND content IS NOT NULL) "
        "OR (type = 'image' AND media_id IS NOT NULL) "
        "OR (type = 'video' AND media_id IS NULL AND content IS NOT NULL)",
    )
    op.create_check_constraint(
        "ck_content_blocks_order_index",
        "content_blocks",
        "order_index >= 0",
    )


def downgrade() -> None:
    op.drop_constraint("ck_content_blocks_order_index", "content_blocks", type_="check")
    op.drop_constraint("ck_content_blocks_type_payload", "content_blocks", type_="check")
    op.drop_constraint("ck_pages_published_at", "pages", type_="check")
    op.drop_constraint("uq_pages_site_slug", "pages", type_="unique")
    op.create_index("ix_pages_slug", "pages", ["slug"], unique=True)
