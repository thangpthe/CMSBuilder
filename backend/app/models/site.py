from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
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
    from app.models.audit_log import AuditLog
    from app.models.media import Media
    from app.models.page import Page
    from app.models.user import User


class Site(Base):
    __tablename__ = "sites"

    __table_args__ = (
        UniqueConstraint("slug", name="uq_sites_slug"),
        CheckConstraint(
            "status IN ('active', 'suspended', 'archived')",
            name="ck_sites_status",
        ),
        CheckConstraint(
            "length(trim(name)) > 0",
            name="ck_sites_name_not_empty",
        ),
        CheckConstraint(
            "length(trim(slug)) > 0",
            name="ck_sites_slug_not_empty",
        ),
        Index(
            "ix_sites_owner_created_id",
            "owner_id",
            text("created_at DESC"),
            text("id DESC"),
        ),
        Index(
            "ix_sites_domain_lower_unique",
            text("lower(domain)"),
            unique=True,
            postgresql_where=text("domain IS NOT NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True,
    )

    owner_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    slug: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    domain: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="active",
        server_default="active",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    owner: Mapped["User"] = relationship(
        "User",
        back_populates="sites",
    )
    pages: Mapped[list["Page"]] = relationship(
        "Page",
        back_populates="site",
        cascade="all, delete-orphan",
    )
    media_items: Mapped[list["Media"]] = relationship(
        "Media",
        back_populates="site",
        cascade="all, delete-orphan",
    )
    audit_logs: Mapped[list["AuditLog"]] = relationship(
        "AuditLog",
        back_populates="site",
        passive_deletes=True,
    )
