"""backfill initial page_versions and page_version_media

Revision ID: 7a1b2c3d4e06
Revises: 7a1b2c3d4e05
Create Date: 2026-12-03 21:45:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "7a1b2c3d4e06"
down_revision: Union[str, Sequence[str], None] = "7a1b2c3d4e05"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create version 1 snapshot for all existing pages
    op.execute(
        sa.text(
            """
            INSERT INTO page_versions (
                page_id,
                site_id,
                version_number,
                title,
                description,
                slug,
                status,
                snapshot,
                created_by,
                restore_of_version_id
            )
            SELECT
                p.id,
                p.site_id,
                1,
                p.title,
                p.description,
                p.slug,
                p.status,
                jsonb_build_object(
                    'title', p.title,
                    'description', p.description,
                    'slug', p.slug,
                    'status', p.status,
                    'blocks', COALESCE(
                        (
                            SELECT jsonb_agg(
                                jsonb_build_object(
                                    'id', cb.id,
                                    'type', cb.type,
                                    'content', cb.content,
                                    'media_id', cb.media_id,
                                    'order_index', cb.order_index
                                )
                                ORDER BY cb.order_index ASC, cb.id ASC
                            )
                            FROM content_blocks cb
                            WHERE cb.page_id = p.id
                        ),
                        '[]'::jsonb
                    )
                ),
                s.owner_id,
                NULL
            FROM pages p
            JOIN sites s ON s.id = p.site_id
            WHERE NOT EXISTS (
                SELECT 1 FROM page_versions pv WHERE pv.page_id = p.id AND pv.version_number = 1
            );
            """
        )
    )

    # Populate page_version_media from current blocks referenced by version 1
    op.execute(
        sa.text(
            """
            INSERT INTO page_version_media (version_id, media_id, site_id)
            SELECT DISTINCT
                pv.id,
                cb.media_id,
                pv.site_id
            FROM page_versions pv
            JOIN content_blocks cb ON cb.page_id = pv.page_id
            WHERE pv.version_number = 1
              AND cb.media_id IS NOT NULL
              AND NOT EXISTS (
                  SELECT 1 FROM page_version_media pvm
                  WHERE pvm.version_id = pv.id AND pvm.media_id = cb.media_id
              );
            """
        )
    )


def downgrade() -> None:
    op.execute(sa.text("DELETE FROM page_version_media;"))
    op.execute(sa.text("DELETE FROM page_versions WHERE version_number = 1;"))
