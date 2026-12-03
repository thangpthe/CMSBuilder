from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

if TYPE_CHECKING:
    from app.models.page import Page
    from app.models.page_version_media import PageVersionMedia
    from app.models.user import User


class PageVersion(Base):
    __tablename__ = "page_versions"

    __table_args__ = (
        ForeignKeyConstraint(
            ["page_id", "site_id"],
            ["pages.id", "pages.site_id"],
            ondelete="CASCADE",
            name="fk_page_versions_page_site",
        ),
        ForeignKeyConstraint(
            ["restore_of_version_id", "page_id"],
            ["page_versions.id", "page_versions.page_id"],
            ondelete="SET NULL",
            name="fk_page_versions_restore_same_page",
        ),
        UniqueConstraint(
            "page_id",
            "version_number",
            name="uq_page_versions_page_version",
        ),
        UniqueConstraint(
            "id",
            "site_id",
            name="uq_page_versions_id_site_id",
        ),
        UniqueConstraint(
            "id",
            "page_id",
            name="uq_page_versions_id_page_id",
        ),
        CheckConstraint(
            "version_number > 0",
            name="ck_page_versions_version_number",
        ),
        CheckConstraint(
            "status IN ('draft', 'published')",
            name="ck_page_versions_status",
        ),
        CheckConstraint(
            "jsonb_typeof(snapshot) = 'object'",
            name="ck_page_versions_snapshot_object",
        ),
        Index(
            "ix_page_versions_page_created",
            "page_id",
            text("created_at DESC"),
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True,
    )

    page_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    site_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    version_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    slug: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    snapshot: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
    )

    created_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    restore_of_version_id: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    page: Mapped["Page"] = relationship(
        "Page",
        back_populates="versions",
        foreign_keys=[page_id],
    )
    author: Mapped["User | None"] = relationship(
        "User",
        foreign_keys=[created_by],
    )
    media_refs: Mapped[list["PageVersionMedia"]] = relationship(
        "PageVersionMedia",
        back_populates="version",
        cascade="all, delete-orphan",
    )
