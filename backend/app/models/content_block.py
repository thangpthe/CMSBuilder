from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

if TYPE_CHECKING:
    from app.models.media import Media
    from app.models.page import Page


class ContentBlock(Base):
    __tablename__ = "content_blocks"

    __table_args__ = (
        ForeignKeyConstraint(
            ["page_id", "site_id"],
            ["pages.id", "pages.site_id"],
            ondelete="CASCADE",
            name="fk_content_blocks_page_site",
        ),
        ForeignKeyConstraint(
            ["media_id", "site_id"],
            ["media.id", "media.site_id"],
            ondelete="RESTRICT",
            name="fk_content_blocks_media_site",
        ),
        CheckConstraint(
            "type IN ('text', 'image', 'video')",
            name="ck_content_blocks_type",
        ),
        CheckConstraint(
            "(type = 'text' AND media_id IS NULL AND content IS NOT NULL) "
            "OR (type = 'image' AND media_id IS NOT NULL) "
            "OR (type = 'video' AND media_id IS NULL AND content IS NOT NULL)",
            name="ck_content_blocks_type_payload",
        ),
        CheckConstraint(
            "order_index >= 0",
            name="ck_content_blocks_order_index",
        ),
        Index(
            "ix_content_blocks_page_order_id",
            "page_id",
            "order_index",
            "id",
        ),
    )

    # Ma block
    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True,
    )

    # Page chua block
    page_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    # Site chua block (phai trung voi Page.site_id va Media.site_id)
    site_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    # Loai block: text, image, video
    type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    # Noi dung text hoac URL video (hoac caption cua image)
    content: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    # Media lien ket voi Image Block
    media_id: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    # Thu tu hien thi
    order_index: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    # Thoi diem tao
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    # Thoi diem cap nhat
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    # Quan he voi Page
    page: Mapped["Page"] = relationship(
        "Page",
        back_populates="content_blocks",
        foreign_keys=[page_id],
    )

    # Quan he voi Media
    media: Mapped["Media | None"] = relationship(
        "Media",
        back_populates="content_blocks",
        foreign_keys=[media_id],
    )
