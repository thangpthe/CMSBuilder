from datetime import datetime, timezone
import re
import unicodedata

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.content_block import ContentBlock
from app.models.page import Page
from app.models.page_version import PageVersion
from app.models.site import Site
from app.services.audit_log_service import record_audit_log
from app.services.page_version_service import create_page_version
from app.services.site_service import resolve_owned_site


# Loi khi khong tim thay Page thuoc User
class PageNotFoundError(Exception):
    pass


# Loi khi Slug bi trung voi Page khac trong cung Site
class SlugConflictError(Exception):
    pass


# Tao Page moi
async def create_page(
    db: AsyncSession,
    owner_id: int,
    title: str,
    description: str | None = None,
    slug: str | None = None,
    site_id: int | None = None,
) -> Page:
    site = await resolve_owned_site(db, owner_id, site_id)

    if slug:
        existing_page_id = await db.scalar(
            select(Page.id).where(
                Page.site_id == site.id,
                Page.slug == slug,
            )
        )
        if existing_page_id is not None:
            raise SlugConflictError(
                "Slug da ton tai trong Site nay. Vui long chon slug khac."
            )

    new_page = Page(
        site_id=site.id,
        title=title.strip(),
        description=description.strip() if description else None,
        slug=slug if slug else None,
        status="draft",
    )

    try:
        db.add(new_page)
        await db.flush()
        await db.refresh(new_page)

        await create_page_version(db, page=new_page, created_by=owner_id)
        await record_audit_log(
            db,
            user_id=owner_id,
            site_id=site.id,
            action="page.create",
            entity_type="page",
            entity_id=new_page.id,
            new_values={
                "title": new_page.title,
                "slug": new_page.slug,
                "status": new_page.status,
            },
        )
        await db.commit()
        return await db.scalar(
            select(Page)
            .options(selectinload(Page.site))
            .where(Page.id == new_page.id)
        ) or new_page

    except Exception:
        await db.rollback()
        raise


# Lay danh sach Page cua User (theo Site hoac tat ca Site cua User)
async def get_user_pages(
    db: AsyncSession,
    owner_id: int,
    skip: int = 0,
    limit: int = 20,
    site_id: int | None = None,
) -> tuple[list[Page], int]:
    conditions = [Site.owner_id == owner_id]
    if site_id is not None:
        conditions.append(Page.site_id == site_id)

    count_statement = (
        select(func.count())
        .select_from(Page)
        .join(Site, Site.id == Page.site_id)
        .where(*conditions)
    )
    total = await db.scalar(count_statement) or 0

    statement = (
        select(Page)
        .join(Site, Site.id == Page.site_id)
        .options(selectinload(Page.site))
        .where(*conditions)
        .order_by(
            Page.created_at.desc(),
            Page.id.desc(),
        )
        .offset(skip)
        .limit(limit)
    )

    items = (await db.scalars(statement)).all()
    return list(items), total


# Lay Page kem ContentBlock va Media lien quan
async def get_user_page_by_id(
    db: AsyncSession,
    page_id: int,
    owner_id: int,
) -> Page | None:
    statement = (
        select(Page)
        .join(Site, Site.id == Page.site_id)
        .options(
            selectinload(Page.site),
            selectinload(Page.content_blocks).selectinload(ContentBlock.media),
        )
        .where(
            Page.id == page_id,
            Site.owner_id == owner_id,
        )
    )
    return await db.scalar(statement)


# Tao Slug duy nhat trong pham vi Site tu tieu de Page
async def generate_unique_slug(
    db: AsyncSession,
    site_id: int,
    title: str,
) -> str:
    title = title.replace("đ", "d").replace("Đ", "D")
    normalized = (
        unicodedata.normalize("NFKD", title)
        .encode("ascii", "ignore")
        .decode("ascii")
    )
    base_slug = re.sub(r"[^a-zA-Z0-9]+", "-", normalized.lower()).strip("-")
    if not base_slug:
        base_slug = "page"

    slug = base_slug
    counter = 2

    while (
        await db.scalar(
            select(Page.id).where(
                Page.site_id == site_id,
                Page.slug == slug,
            )
        )
        is not None
    ):
        slug = f"{base_slug}-{counter}"
        counter += 1

    return slug


# Cap nhat Page thuoc User
async def update_page(
    db: AsyncSession,
    page_id: int,
    owner_id: int,
    title: str | None = None,
    description: str | None = None,
    slug: str | None = None,
    status: str | None = None,
    description_provided: bool = False,
    slug_provided: bool = False,
) -> Page:
    statement = (
        select(Page)
        .join(Site, Site.id == Page.site_id)
        .options(selectinload(Page.site))
        .where(
            Page.id == page_id,
            Site.owner_id == owner_id,
        )
    )
    page = await db.scalar(statement)

    if page is None:
        raise PageNotFoundError("Khong tim thay Page.")

    old_values = {
        "title": page.title,
        "slug": page.slug,
        "status": page.status,
    }

    if title is not None:
        page.title = title.strip()

    if description_provided:
        page.description = description.strip() if description else None

    if slug_provided:
        if slug:
            existing_page_id = await db.scalar(
                select(Page.id).where(
                    Page.site_id == page.site_id,
                    Page.slug == slug,
                    Page.id != page_id,
                )
            )
            if existing_page_id is not None:
                raise SlugConflictError(
                    "Slug da ton tai trong Site nay. Vui long chon slug khac."
                )
            page.slug = slug
        else:
            page.slug = None

    if status is not None:
        if status == "published":
            if not page.slug:
                page.slug = await generate_unique_slug(db, page.site_id, page.title)
            page.status = "published"
            if page.published_at is None:
                page.published_at = datetime.now(timezone.utc)
        else:
            page.status = "draft"
            page.published_at = None

    try:
        await db.flush()
        await record_audit_log(
            db,
            user_id=owner_id,
            site_id=page.site_id,
            action="page.update",
            entity_type="page",
            entity_id=page.id,
            old_values=old_values,
            new_values={
                "title": page.title,
                "slug": page.slug,
                "status": page.status,
            },
        )
        await db.commit()
        await db.refresh(page)
        return page

    except Exception:
        await db.rollback()
        raise


# Xoa Page thuoc User (tu dong cascade xoa ContentBlock va PageVersion)
async def delete_page(
    db: AsyncSession,
    page_id: int,
    owner_id: int,
) -> None:
    statement = (
        select(Page)
        .join(Site, Site.id == Page.site_id)
        .where(
            Page.id == page_id,
            Site.owner_id == owner_id,
        )
    )
    page = await db.scalar(statement)

    if page is None:
        raise PageNotFoundError("Khong tim thay Page.")

    try:
        await record_audit_log(
            db,
            user_id=owner_id,
            site_id=page.site_id,
            action="page.delete",
            entity_type="page",
            entity_id=page.id,
            old_values={"title": page.title, "slug": page.slug, "status": page.status},
        )
        # Clear self-referential restore_of_version_id before deleting page_versions
        # so composite FK ON DELETE SET NULL does not attempt to nullify NOT NULL page_id
        await db.execute(
            update(PageVersion)
            .where(
                PageVersion.page_id == page.id,
                PageVersion.restore_of_version_id.is_not(None),
            )
            .values(restore_of_version_id=None)
        )
        await db.flush()
        await db.delete(page)
        await db.commit()

    except Exception:
        await db.rollback()
        raise


# Publish Page va tao immutable PageVersion moi
async def publish_page(
    db: AsyncSession,
    page_id: int,
    owner_id: int,
) -> Page:
    statement = (
        select(Page)
        .join(Site, Site.id == Page.site_id)
        .options(selectinload(Page.site))
        .where(
            Page.id == page_id,
            Site.owner_id == owner_id,
        )
    )
    page = await db.scalar(statement)

    if page is None:
        raise PageNotFoundError("Khong tim thay Page.")

    old_status = page.status

    if not page.slug:
        page.slug = await generate_unique_slug(db, page.site_id, page.title)

    page.status = "published"
    if page.published_at is None:
        page.published_at = datetime.now(timezone.utc)

    try:
        await db.flush()
        version = await create_page_version(db, page=page, created_by=owner_id)
        await record_audit_log(
            db,
            user_id=owner_id,
            site_id=page.site_id,
            action="page.publish",
            entity_type="page",
            entity_id=page.id,
            old_values={"status": old_status},
            new_values={
                "status": page.status,
                "slug": page.slug,
                "version_number": version.version_number,
            },
        )
        await db.commit()
        await db.refresh(page)
        return page

    except Exception:
        await db.rollback()
        raise


# Unpublish Page
async def unpublish_page(
    db: AsyncSession,
    page_id: int,
    owner_id: int,
) -> Page:
    statement = (
        select(Page)
        .join(Site, Site.id == Page.site_id)
        .options(selectinload(Page.site))
        .where(
            Page.id == page_id,
            Site.owner_id == owner_id,
        )
    )
    page = await db.scalar(statement)

    if page is None:
        raise PageNotFoundError("Khong tim thay Page.")

    old_status = page.status
    page.status = "draft"
    page.published_at = None

    try:
        await db.flush()
        await record_audit_log(
            db,
            user_id=owner_id,
            site_id=page.site_id,
            action="page.unpublish",
            entity_type="page",
            entity_id=page.id,
            old_values={"status": old_status},
            new_values={"status": page.status},
        )
        await db.commit()
        await db.refresh(page)
        return page

    except Exception:
        await db.rollback()
        raise


# Lay Page da Publish theo Slug (ho tro loc theo site_slug hoac verified Host domain)
async def get_published_page_by_slug(
    db: AsyncSession,
    slug: str,
    site_slug: str | None = None,
    host_domain: str | None = None,
) -> Page | None:
    clean_slug = slug.strip().strip("/").lower()

    conditions = [
        func.lower(func.trim(Page.slug, "/")) == clean_slug,
    ]
    if clean_slug.isdigit():
        conditions.append(Page.id == int(clean_slug))

    site_filters = [Site.status == "active"]

    # If request arrives on a custom domain matching an active Site, bind strictly to that Site
    if host_domain:
        clean_host = host_domain.strip().lower().rstrip(".")
        matched_site = await db.scalar(
            select(Site).where(
                func.lower(Site.domain) == clean_host,
                Site.status == "active",
            )
        )
        if matched_site is not None:
            if site_slug and matched_site.slug.lower() != site_slug.strip().lower():
                # Prevent accessing a different site_slug while spoofing or mismatching Host
                return None
            site_filters.append(Site.id == matched_site.id)
        elif site_slug:
            site_filters.append(func.lower(Site.slug) == site_slug.strip().lower())
    elif site_slug:
        site_filters.append(func.lower(Site.slug) == site_slug.strip().lower())

    statement = (
        select(Page)
        .join(Site, Site.id == Page.site_id)
        .options(
            selectinload(Page.site).selectinload(Site.owner),
            selectinload(Page.content_blocks).selectinload(ContentBlock.media),
        )
        .where(
            or_(*conditions),
            Page.status == "published",
            *site_filters,
        )
        .order_by(Page.published_at.desc().nullslast(), Page.id.desc())
    )

    return await db.scalar(statement)


# Lay tat ca cac Page da Publish tu cac Site dang active
async def get_all_published_pages(
    db: AsyncSession,
    skip: int = 0,
    limit: int = 50,
    site_id: int | None = None,
    site_slug: str | None = None,
) -> tuple[list[Page], int]:
    filters = [
        Page.status == "published",
        Site.status == "active",
    ]
    if site_id is not None:
        filters.append(Page.site_id == site_id)
    if site_slug:
        filters.append(func.lower(Site.slug) == site_slug.strip().lower())

    count_statement = (
        select(func.count())
        .select_from(Page)
        .join(Site, Site.id == Page.site_id)
        .where(*filters)
    )
    total = await db.scalar(count_statement) or 0

    statement = (
        select(Page)
        .join(Site, Site.id == Page.site_id)
        .options(
            selectinload(Page.site).selectinload(Site.owner),
            selectinload(Page.content_blocks),
        )
        .where(*filters)
        .order_by(
            Page.published_at.desc().nullslast(),
            Page.updated_at.desc(),
            Page.id.desc(),
        )
        .offset(skip)
        .limit(limit)
    )

    items = list((await db.scalars(statement)).all())
    return items, total


