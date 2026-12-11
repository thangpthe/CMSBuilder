import re
import unicodedata

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.page_version import PageVersion
from app.models.site import Site
from app.models.user import User
from app.services.audit_log_service import record_audit_log


class SiteNotFoundError(Exception):
    pass


class SiteSlugConflictError(Exception):
    pass


class SiteDomainConflictError(Exception):
    pass


async def _generate_unique_site_slug(db: AsyncSession, seed: str, exclude_site_id: int | None = None) -> str:
    seed = seed.replace("đ", "d").replace("Đ", "D")
    normalized = (
        unicodedata.normalize("NFKD", seed)
        .encode("ascii", "ignore")
        .decode("ascii")
    )
    base_slug = re.sub(r"[^a-zA-Z0-9]+", "-", normalized.lower()).strip("-") or "site"
    base_slug = base_slug[:85]

    candidate = base_slug
    counter = 2
    while True:
        stmt = select(Site.id).where(Site.slug == candidate)
        if exclude_site_id is not None:
            stmt = stmt.where(Site.id != exclude_site_id)
        if await db.scalar(stmt) is None:
            return candidate
        candidate = f"{base_slug}-{counter}"
        counter += 1


async def get_or_create_default_site(db: AsyncSession, owner_id: int) -> Site:
    """Return the owner's earliest active site (or any site), creating a default one if none exists."""
    site = await db.scalar(
        select(Site)
        .where(Site.owner_id == owner_id, Site.status == "active")
        .order_by(Site.id.asc())
    )
    if site is not None:
        return site

    any_site = await db.scalar(
        select(Site)
        .where(Site.owner_id == owner_id)
        .order_by(Site.id.asc())
    )
    if any_site is not None:
        return any_site

    user = await db.scalar(select(User).where(User.id == owner_id))
    username = user.username if user else f"user-{owner_id}"
    slug = await _generate_unique_site_slug(db, f"{username}-{owner_id}")
    new_site = Site(
        owner_id=owner_id,
        name=f"{username} Site"[:255],
        slug=slug,
        status="active",
    )
    db.add(new_site)
    await db.flush()
    await db.refresh(new_site)
    await record_audit_log(
        db,
        user_id=owner_id,
        site_id=new_site.id,
        action="site.create",
        entity_type="site",
        entity_id=new_site.id,
        new_values={"name": new_site.name, "slug": new_site.slug, "status": new_site.status},
    )
    await db.commit()
    await db.refresh(new_site)
    return new_site


async def resolve_owned_site(
    db: AsyncSession,
    owner_id: int,
    site_id: int | None = None,
) -> Site:
    """Resolve the target Site owned by owner_id, or fall back to their default Site."""
    if site_id is None:
        return await get_or_create_default_site(db, owner_id)

    site = await db.scalar(
        select(Site).where(Site.id == site_id, Site.owner_id == owner_id)
    )
    if site is None:
        raise SiteNotFoundError("Khong tim thay Site.")
    return site


async def create_site(
    db: AsyncSession,
    owner_id: int,
    name: str,
    slug: str | None = None,
    domain: str | None = None,
) -> Site:
    cleaned_name = name.strip()
    if slug:
        existing = await db.scalar(select(Site.id).where(Site.slug == slug))
        if existing is not None:
            raise SiteSlugConflictError("Slug site da ton tai.")
        resolved_slug = slug
    else:
        resolved_slug = await _generate_unique_site_slug(db, cleaned_name)

    if domain:
        existing_domain = await db.scalar(
            select(Site.id).where(func.lower(Site.domain) == domain.lower())
        )
        if existing_domain is not None:
            raise SiteDomainConflictError("Domain da duoc su dung boi site khac.")

    new_site = Site(
        owner_id=owner_id,
        name=cleaned_name,
        slug=resolved_slug,
        domain=domain,
        status="active",
    )

    try:
        db.add(new_site)
        await db.flush()
        await record_audit_log(
            db,
            user_id=owner_id,
            site_id=new_site.id,
            action="site.create",
            entity_type="site",
            entity_id=new_site.id,
            new_values={
                "name": new_site.name,
                "slug": new_site.slug,
                "domain": new_site.domain,
                "status": new_site.status,
            },
        )
        await db.commit()
        await db.refresh(new_site)
        return new_site
    except Exception:
        await db.rollback()
        raise


async def get_user_sites(
    db: AsyncSession,
    owner_id: int,
    skip: int = 0,
    limit: int = 20,
) -> tuple[list[Site], int]:
    total = (
        await db.scalar(
            select(func.count())
            .select_from(Site)
            .where(Site.owner_id == owner_id)
        )
        or 0
    )
    items = list(
        (await db.scalars(
            select(Site)
            .where(Site.owner_id == owner_id)
            .order_by(Site.created_at.desc(), Site.id.desc())
            .offset(skip)
            .limit(limit)
        )).all()
    )
    return items, total


async def get_user_site_by_id(db: AsyncSession, site_id: int, owner_id: int) -> Site | None:
    return await db.scalar(
        select(Site).where(Site.id == site_id, Site.owner_id == owner_id)
    )


async def update_site(
    db: AsyncSession,
    site_id: int,
    owner_id: int,
    *,
    name: str | None = None,
    slug: str | None = None,
    domain: str | None = None,
    status: str | None = None,
    slug_provided: bool = False,
    domain_provided: bool = False,
) -> Site:
    site = await get_user_site_by_id(db, site_id, owner_id)
    if site is None:
        raise SiteNotFoundError("Khong tim thay Site.")

    old_values = {
        "name": site.name,
        "slug": site.slug,
        "domain": site.domain,
        "status": site.status,
    }

    if name is not None:
        site.name = name.strip()

    if slug_provided:
        if not slug:
            raise SiteSlugConflictError("Slug site khong duoc de trong.")
        existing = await db.scalar(
            select(Site.id).where(Site.slug == slug, Site.id != site_id)
        )
        if existing is not None:
            raise SiteSlugConflictError("Slug site da ton tai.")
        site.slug = slug

    if domain_provided:
        if domain:
            existing_domain = await db.scalar(
                select(Site.id).where(
                    func.lower(Site.domain) == domain.lower(),
                    Site.id != site_id,
                )
            )
            if existing_domain is not None:
                raise SiteDomainConflictError("Domain da duoc su dung boi site khac.")
            site.domain = domain
        else:
            site.domain = None

    if status is not None:
        site.status = status

    try:
        await record_audit_log(
            db,
            user_id=owner_id,
            site_id=site.id,
            action="site.update",
            entity_type="site",
            entity_id=site.id,
            old_values=old_values,
            new_values={
                "name": site.name,
                "slug": site.slug,
                "domain": site.domain,
                "status": site.status,
            },
        )
        await db.commit()
        await db.refresh(site)
        return site
    except Exception:
        await db.rollback()
        raise


async def delete_site(db: AsyncSession, site_id: int, owner_id: int) -> None:
    site = await get_user_site_by_id(db, site_id, owner_id)
    if site is None:
        raise SiteNotFoundError("Khong tim thay Site.")

    try:
        await record_audit_log(
            db,
            user_id=owner_id,
            site_id=None,
            action="site.delete",
            entity_type="site",
            entity_id=site.id,
            old_values={"name": site.name, "slug": site.slug, "status": site.status},
        )
        await db.execute(
            update(PageVersion)
            .where(
                PageVersion.site_id == site.id,
                PageVersion.restore_of_version_id.is_not(None),
            )
            .values(restore_of_version_id=None)
        )
        await db.flush()
        await db.delete(site)
        await db.commit()
    except Exception:
        await db.rollback()
        raise


