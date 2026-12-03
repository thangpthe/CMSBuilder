"""create sites table and backfill default site per user

Revision ID: 7a1b2c3d4e01
Revises: 6fe20d385620
Create Date: 2026-12-03 21:40:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "7a1b2c3d4e01"
down_revision: Union[str, Sequence[str], None] = "6fe20d385620"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "sites",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("owner_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("slug", sa.String(length=100), nullable=False),
        sa.Column("domain", sa.String(length=255), nullable=True),
        sa.Column("status", sa.String(length=20), server_default="active", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug", name="uq_sites_slug"),
        sa.CheckConstraint(
            "status IN ('active', 'suspended', 'archived')",
            name="ck_sites_status",
        ),
        sa.CheckConstraint(
            "length(trim(name)) > 0",
            name="ck_sites_name_not_empty",
        ),
        sa.CheckConstraint(
            "length(trim(slug)) > 0",
            name="ck_sites_slug_not_empty",
        ),
    )
    op.create_index("ix_sites_id", "sites", ["id"], unique=False)
    op.create_index(
        "ix_sites_owner_created_id",
        "sites",
        ["owner_id", sa.text("created_at DESC"), sa.text("id DESC")],
        unique=False,
    )
    op.create_index(
        "ix_sites_domain_lower_unique",
        "sites",
        [sa.text("lower(domain)")],
        unique=True,
        postgresql_where=sa.text("domain IS NOT NULL"),
    )

    # Backfill one default Site per existing User with globally unique lowercase slug
    op.execute(
        sa.text(
            """
            INSERT INTO sites (owner_id, name, slug, status)
            SELECT
                u.id,
                LEFT(u.username || ' Site', 255),
                LEFT(
                    COALESCE(
                        NULLIF(trim(both '-' FROM regexp_replace(lower(u.username), '[^a-z0-9]+', '-', 'g')), ''),
                        'site'
                    ),
                    85
                ) || '-' || u.id::text,
                'active'
            FROM users u
            WHERE NOT EXISTS (
                SELECT 1 FROM sites s WHERE s.owner_id = u.id
            );
            """
        )
    )


def downgrade() -> None:
    op.drop_index("ix_sites_domain_lower_unique", table_name="sites")
    op.drop_index("ix_sites_owner_created_id", table_name="sites")
    op.drop_index("ix_sites_id", table_name="sites")
    op.drop_table("sites")
