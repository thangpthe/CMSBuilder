from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.content_block import ContentBlock
from app.models.media import Media
from app.models.page import Page
from app.models.page_version import PageVersion
from app.models.page_version_media import PageVersionMedia
from app.models.site import Site
from app.services.audit_log_service import record_audit_log


class PageVersionNotFoundError(Exception):
    pass


class PageVersionMediaMissingError(Exception):
    pass


async def build_page_snapshot(db: AsyncSession, page: Page) -> tuple[dict[str, Any], list[int]]:
    """Build an immutable JSONB snapshot of a page and its ordered blocks."""
    blocks = list(
        (await db.scalars(
            select(ContentBlock)
            .where(ContentBlock.page_id == page.id)
            .order_by(ContentBlock.order_index.asc(), ContentBlock.id.asc())
        )).all()
    )

    block_dicts: list[dict[str, Any]] = []
    media_ids: list[int] = []
    seen_media: set[int] = set()

    for b in blocks:
        block_dicts.append(
            {
                "id": b.id,
                "type": b.type,
                "content": b.content,
                "media_id": b.media_id,
                "order_index": b.order_index,
            }
        )
        if b.media_id is not None and b.media_id not in seen_media:
            seen_media.add(b.media_id)
            media_ids.append(b.media_id)

    snapshot: dict[str, Any] = {
        "title": page.title,
        "description": page.description,
        "slug": page.slug,
        "status": page.status,
        "blocks": block_dicts,
    }
    return snapshot, media_ids


async def create_page_version(
    db: AsyncSession,
    page: Page,
    created_by: int | None,
    restore_of_version_id: int | None = None,
) -> PageVersion:
    """Create the next immutable numbered version for a Page and register its media refs."""
    max_ver = await db.scalar(
        select(func.max(PageVersion.version_number)).where(
            PageVersion.page_id == page.id
        )
    )
    next_version = (max_ver or 0) + 1
    snapshot, media_ids = await build_page_snapshot(db, page)

    version = PageVersion(
        page_id=page.id,
        site_id=page.site_id,
        version_number=next_version,
        title=page.title,
        description=page.description,
        slug=page.slug,
        status=page.status,
        snapshot=snapshot,
        created_by=created_by,
        restore_of_version_id=restore_of_version_id,
    )
    db.add(version)
    await db.flush()

    for mid in media_ids:
        db.add(
            PageVersionMedia(
                version_id=version.id,
                media_id=mid,
                site_id=page.site_id,
            )
        )

    return version


async def get_page_versions(
    db: AsyncSession,
    page_id: int,
    owner_id: int,
) -> list[PageVersion] | None:
    """Return all versions for a page owned by owner_id, or None if page not found/unauthorized."""
    page = await db.scalar(
        select(Page)
        .join(Site, Site.id == Page.site_id)
        .where(Page.id == page_id, Site.owner_id == owner_id)
    )
    if page is None:
        return None

    return list(
        (await db.scalars(
            select(PageVersion)
            .where(PageVersion.page_id == page.id)
            .order_by(PageVersion.version_number.desc())
        )).all()
    )


async def restore_page_version(
    db: AsyncSession,
    page_id: int,
    version_id: int,
    owner_id: int,
) -> Page:
    """Restore a historical PageVersion by applying its snapshot and creating a new version."""
    page = await db.scalar(
        select(Page)
        .join(Site, Site.id == Page.site_id)
        .where(Page.id == page_id, Site.owner_id == owner_id)
    )
    if page is None:
        raise PageVersionNotFoundError("Khong tim thay Page.")

    target_version = await db.scalar(
        select(PageVersion).where(
            PageVersion.id == version_id,
            PageVersion.page_id == page.id,
        )
    )
    if target_version is None:
        raise PageVersionNotFoundError("Khong tim thay phien ban trang.")

    snapshot = target_version.snapshot or {}
    blocks_data = snapshot.get("blocks") or []

    # Verify all referenced media still exist within the same Site
    referenced_media_ids = {
        b.get("media_id")
        for b in blocks_data
        if isinstance(b, dict) and b.get("media_id") is not None
    }
    if referenced_media_ids:
        existing_media_ids = set(
            (await db.scalars(
                select(Media.id).where(
                    Media.id.in_(referenced_media_ids),
                    Media.site_id == page.site_id,
                )
            )).all()
        )
        missing = referenced_media_ids - existing_media_ids
        if missing:
            raise PageVersionMediaMissingError(
                "Mot hoac nhieu media trong phien ban nay khong con ton tai trong Site."
            )

    try:
        old_values = {
            "title": page.title,
            "slug": page.slug,
            "status": page.status,
        }

        page.title = target_version.title
        page.description = target_version.description

        # Keep slug unique within site if target slug is set
        if target_version.slug:
            conflict = await db.scalar(
                select(Page.id).where(
                    Page.site_id == page.site_id,
                    Page.slug == target_version.slug,
                    Page.id != page.id,
                )
            )
            if conflict is None:
                page.slug = target_version.slug
        else:
            page.slug = None

        if target_version.status == "published":
            page.status = "published"
            if page.published_at is None:
                page.published_at = datetime.now(timezone.utc)
        else:
            page.status = "draft"
            page.published_at = None

        # Replace current content_blocks with snapshot blocks
        existing_blocks = list(
            (await db.scalars(
                select(ContentBlock).where(ContentBlock.page_id == page.id)
            )).all()
        )
        for eb in existing_blocks:
            await db.delete(eb)
        await db.flush()

        for idx, b in enumerate(blocks_data):
            if not isinstance(b, dict):
                continue
            b_type = b.get("type", "text")
            b_media_id = b.get("media_id") if b_type == "image" else None
            b_content = b.get("content")
            if b_type in ("text", "video") and b_content is None:
                b_content = ""
            db.add(
                ContentBlock(
                    page_id=page.id,
                    site_id=page.site_id,
                    type=b_type,
                    content=b_content,
                    media_id=b_media_id,
                    order_index=b.get("order_index", idx),
                )
            )
        await db.flush()

        # Restoring creates a new immutable version (never mutates historical versions)
        new_version = await create_page_version(
            db,
            page=page,
            created_by=owner_id,
            restore_of_version_id=target_version.id,
        )

        await record_audit_log(
            db,
            user_id=owner_id,
            site_id=page.site_id,
            action="page.restore",
            entity_type="page",
            entity_id=page.id,
            old_values=old_values,
            new_values={
                "restored_from_version_id": target_version.id,
                "new_version_number": new_version.version_number,
                "title": page.title,
                "status": page.status,
            },
        )
        await db.commit()
        await db.refresh(page)
        return page
    except Exception:
        await db.rollback()
        raise


