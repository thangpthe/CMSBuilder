from datetime import datetime, timezone
import re
import unicodedata

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.content_block import ContentBlock
from app.models.page import Page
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
def create_page(
    db: Session,
    owner_id: int,
    title: str,
    description: str | None = None,
    slug: str | None = None,
    site_id: int | None = None,
) -> Page:
    site = resolve_owned_site(db, owner_id, site_id)

    if slug:
        existing_page_id = db.scalar(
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
        db.flush()
        db.refresh(new_page)

        create_page_version(db, page=new_page, created_by=owner_id)
        record_audit_log(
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
        db.commit()
        return db.scalar(
            select(Page)
            .options(selectinload(Page.site))
            .where(Page.id == new_page.id)
        ) or new_page

    except Exception:
        db.rollback()
        raise


# Lay danh sach Page cua User (theo Site hoac tat ca Site cua User)
def get_user_pages(
    db: Session,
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
    total = db.scalar(count_statement) or 0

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

    items = db.scalars(statement).all()
    return list(items), total


# Lay Page kem ContentBlock va Media lien quan
def get_user_page_by_id(
    db: Session,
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
    return db.scalar(statement)


# Tao Slug duy nhat trong pham vi Site tu tieu de Page
def generate_unique_slug(
    db: Session,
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
        db.scalar(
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
def update_page(
    db: Session,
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
    page = db.scalar(statement)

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
            existing_page_id = db.scalar(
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
                page.slug = generate_unique_slug(db, page.site_id, page.title)
            page.status = "published"
            if page.published_at is None:
                page.published_at = datetime.now(timezone.utc)
        else:
            page.status = "draft"
            page.published_at = None

    try:
        db.flush()
        record_audit_log(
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
        db.commit()
        db.refresh(page)
        return page

    except Exception:
        db.rollback()
        raise


# Xoa Page thuoc User (tu dong cascade xoa ContentBlock va PageVersion)
def delete_page(
    db: Session,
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
    page = db.scalar(statement)

    if page is None:
        raise PageNotFoundError("Khong tim thay Page.")

    try:
        record_audit_log(
            db,
            user_id=owner_id,
            site_id=page.site_id,
            action="page.delete",
            entity_type="page",
            entity_id=page.id,
            old_values={"title": page.title, "slug": page.slug, "status": page.status},
        )
        db.delete(page)
        db.commit()

    except Exception:
        db.rollback()
        raise


# Publish Page va tao immutable PageVersion moi
def publish_page(
    db: Session,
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
    page = db.scalar(statement)

    if page is None:
        raise PageNotFoundError("Khong tim thay Page.")

    old_status = page.status

    if not page.slug:
        page.slug = generate_unique_slug(db, page.site_id, page.title)

    page.status = "published"
    if page.published_at is None:
        page.published_at = datetime.now(timezone.utc)

    try:
        db.flush()
        version = create_page_version(db, page=page, created_by=owner_id)
        record_audit_log(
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
        db.commit()
        db.refresh(page)
        return page

    except Exception:
        db.rollback()
        raise


# Unpublish Page
def unpublish_page(
    db: Session,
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
    page = db.scalar(statement)

    if page is None:
        raise PageNotFoundError("Khong tim thay Page.")

    old_status = page.status
    page.status = "draft"
    page.published_at = None

    try:
        db.flush()
        record_audit_log(
            db,
            user_id=owner_id,
            site_id=page.site_id,
            action="page.unpublish",
            entity_type="page",
            entity_id=page.id,
            old_values={"status": old_status},
            new_values={"status": page.status},
        )
        db.commit()
        db.refresh(page)
        return page

    except Exception:
        db.rollback()
        raise


# Lay Page da Publish theo Slug (ho tro loc theo site_slug hoac custom domain)
def get_published_page_by_slug(
    db: Session,
    slug: str,
    site_slug: str | None = None,
    domain: str | None = None,
) -> Page | None:
    clean_slug = slug.strip().strip("/").lower()

    conditions = [
        func.lower(func.trim(Page.slug, "/")) == clean_slug,
    ]
    if clean_slug.isdigit():
        conditions.append(Page.id == int(clean_slug))

    site_filters = [Site.status == "active"]
    if domain:
        site_filters.append(func.lower(Site.domain) == domain.strip().lower())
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

    return db.scalar(statement)


# Lay tat ca cac Page da Publish tu cac Site dang active
def get_all_published_pages(
    db: Session,
    skip: int = 0,
    limit: int = 50,
    site_id: int | None = None,
) -> tuple[list[Page], int]:
    filters = [
        Page.status == "published",
        Site.status == "active",
    ]
    if site_id is not None:
        filters.append(Page.site_id == site_id)

    count_statement = (
        select(func.count())
        .select_from(Page)
        .join(Site, Site.id == Page.site_id)
        .where(*filters)
    )
    total = db.scalar(count_statement) or 0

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

    items = list(db.scalars(statement).all())
    return items, total
