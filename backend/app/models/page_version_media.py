from typing import TYPE_CHECKING

from sqlalchemy import ForeignKeyConstraint, Index, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

if TYPE_CHECKING:
    from app.models.media import Media
    from app.models.page_version import PageVersion


class PageVersionMedia(Base):
    __tablename__ = "page_version_media"

    __table_args__ = (
        ForeignKeyConstraint(
            ["version_id", "site_id"],
            ["page_versions.id", "page_versions.site_id"],
            ondelete="CASCADE",
            name="fk_pvm_version_site",
        ),
        ForeignKeyConstraint(
            ["media_id", "site_id"],
            ["media.id", "media.site_id"],
            ondelete="RESTRICT",
            name="fk_pvm_media_site",
        ),
        Index(
            "ix_page_version_media_media_id",
            "media_id",
        ),
    )

    version_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    media_id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    site_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    version: Mapped["PageVersion"] = relationship(
        "PageVersion",
        back_populates="media_refs",
        foreign_keys=[version_id],
    )
    media: Mapped["Media"] = relationship(
        "Media",
        back_populates="version_media",
        foreign_keys=[media_id],
    )
