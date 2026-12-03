from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

if TYPE_CHECKING:
    from app.models.content_block import ContentBlock
    from app.models.page_version_media import PageVersionMedia
    from app.models.site import Site


class Media(Base):
    __tablename__ = "media"

    __table_args__ = (
        UniqueConstraint(
            "stored_filename",
            name="uq_media_stored_filename",
        ),
        UniqueConstraint(
            "id",
            "site_id",
            name="uq_media_id_site_id",
        ),
        CheckConstraint(
            "size_bytes > 0",
            name="ck_media_size_bytes_positive",
        ),
        Index(
            "ix_media_site_created_id",
            "site_id",
            text("created_at DESC"),
            text("id DESC"),
        ),
    )

    # Ma hinh anh
    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True,
    )

    # Site so huu hinh anh
    site_id: Mapped[int] = mapped_column(
        ForeignKey("sites.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Ten file ban dau
    original_filename: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    # Ten file sau khi doi
    stored_filename: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    # Duong dan tuong doi cua file
    file_path: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )

    # Dinh dang anh thuc te
    mime_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    # Dung luong file tinh bang byte
    size_bytes: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    # Thoi diem tai anh
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    # Quan he: Media thuoc ve mot Site
    site: Mapped["Site"] = relationship(
        "Site",
        back_populates="media_items",
    )

    # Quan he: Media co the duoc su dung trong nhieu content block
    content_blocks: Mapped[list["ContentBlock"]] = relationship(
        "ContentBlock",
        back_populates="media",
        passive_deletes="all",
        foreign_keys="[ContentBlock.media_id]",
    )

    # Quan he: Media duoc tham chieu trong cac PageVersion
    version_media: Mapped[list["PageVersionMedia"]] = relationship(
        "PageVersionMedia",
        back_populates="media",
        passive_deletes="all",
        foreign_keys="[PageVersionMedia.media_id]",
    )
