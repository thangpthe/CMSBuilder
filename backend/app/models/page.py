from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

if TYPE_CHECKING:
    from app.models.content_block import ContentBlock
    from app.models.page_version import PageVersion
    from app.models.site import Site


class Page(Base):
    __tablename__ = "pages"

    __table_args__ = (
        UniqueConstraint(
            "site_id",
            "slug",
            name="uq_pages_site_slug",
        ),
        UniqueConstraint(
            "id",
            "site_id",
            name="uq_pages_id_site_id",
        ),
        CheckConstraint(
            "status IN ('draft', 'published')",
            name="ck_pages_status",
        ),
        CheckConstraint(
            "status <> 'published' OR published_at IS NOT NULL",
            name="ck_pages_published_at",
        ),
        Index(
            "ix_pages_site_created_id",
            "site_id",
            text("created_at DESC"),
            text("id DESC"),
        ),
    )

    # Ma trang
    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True,
    )

    # Site chua trang
    site_id: Mapped[int] = mapped_column(
        ForeignKey("sites.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Tieu de trang
    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    # Mo ta trang
    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    # Duong dan duy nhat trong pham vi Site (null allowed for drafts)
    slug: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    # Trang thai Draft hoac Published
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="draft",
        server_default="draft",
    )

    # Thoi diem tao trang
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    # Thoi diem cap nhat trang
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    # Thoi diem xuat ban
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Quan he voi Site
    site: Mapped["Site"] = relationship(
        "Site",
        back_populates="pages",
    )

    # Mot Page co nhieu ContentBlock
    content_blocks: Mapped[list["ContentBlock"]] = relationship(
        "ContentBlock",
        back_populates="page",
        cascade="all, delete-orphan",
        order_by="ContentBlock.order_index",
        foreign_keys="[ContentBlock.page_id]",
    )

    # Lich su phien ban cua Page
    versions: Mapped[list["PageVersion"]] = relationship(
        "PageVersion",
        back_populates="page",
        cascade="all, delete-orphan",
        order_by="PageVersion.version_number.desc()",
        foreign_keys="[PageVersion.page_id]",
    )
