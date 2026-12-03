import re
import unicodedata

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.site import Site
from app.models.user import User
from app.services.audit_log_service import record_audit_log


class SiteNotFoundError(Exception):
    pass


class SiteSlugConflictError(Exception):
    pass


class SiteDomainConflictError(Exception):
    pass


def _generate_unique_site_slug(db: Session, seed: str, exclude_site_id: int | None = None) -> str:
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
        if db.scalar(stmt) is None:
            return candidate
        candidate = f"{base_slug}-{counter}"
        counter += 1


def get_or_create_default_site(db: Session, owner_id: int) -> Site:
    """Return the owner's earliest active site (or any site), creating a default one if none exists."""
    site = db.scalar(
        select(Site)
        .where(Site.owner_id == owner_id, Site.status == "active")
        .order_by(Site.id.asc())
    )
    if site is not None:
        return site

    any_site = db.scalar(
        select(Site)
        .where(Site.owner_id == owner_id)
        .order_by(Site.id.asc())
    )
    if any_site is not None:
        return any_site

    user = db.scalar(select(User).where(User.id == owner_id))
    username = user.username if user else f"user-{owner_id}"
    slug = _generate_unique_site_slug(db, f"{username}-{owner_id}")
    new_site = Site(
        owner_id=owner_id,
        name=f"{username} Site"[:255],
        slug=slug,
        status="active",
    )
    db.add(new_site)
    db.flush()
    db.refresh(new_site)
    record_audit_log(
        db,
        user_id=owner_id,
        site_id=new_site.id,
        action="site.create",
        entity_type="site",
        entity_id=new_site.id,
        new_values={"name": new_site.name, "slug": new_site.slug, "status": new_site.status},
    )
    db.commit()
    db.refresh(new_site)
    return new_site


def resolve_owned_site(
    db: Session,
    owner_id: int,
    site_id: int | None = None,
) -> Site:
    """Resolve the target Site owned by owner_id, or fall back to their default Site."""
    if site_id is None:
        return get_or_create_default_site(db, owner_id)

    site = db.scalar(
        select(Site).where(Site.id == site_id, Site.owner_id == owner_id)
    )
    if site is None:
        raise SiteNotFoundError("Khong tim thay Site.")
    return site


def create_site(
    db: Session,
    owner_id: int,
    name: str,
    slug: str | None = None,
    domain: str | None = None,
) -> Site:
    cleaned_name = name.strip()
    if slug:
        existing = db.scalar(select(Site.id).where(Site.slug == slug))
        if existing is not None:
            raise SiteSlugConflictError("Slug site da ton tai.")
        resolved_slug = slug
    else:
        resolved_slug = _generate_unique_site_slug(db, cleaned_name)

    if domain:
        existing_domain = db.scalar(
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
        db.flush()
        record_audit_log(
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
        db.commit()
        db.refresh(new_site)
        return new_site
    except Exception:
        db.rollback()
        raise


def get_user_sites(
    db: Session,
    owner_id: int,
    skip: int = 0,
    limit: int = 20,
) -> tuple[list[Site], int]:
    total = (
        db.scalar(
            select(func.count())
            .select_from(Site)
            .where(Site.owner_id == owner_id)
        )
        or 0
    )
    items = list(
        db.scalars(
            select(Site)
            .where(Site.owner_id == owner_id)
            .order_by(Site.created_at.desc(), Site.id.desc())
            .offset(skip)
            .limit(limit)
        ).all()
    )
    return items, total


def get_user_site_by_id(db: Session, site_id: int, owner_id: int) -> Site | None:
    return db.scalar(
        select(Site).where(Site.id == site_id, Site.owner_id == owner_id)
    )


def update_site(
    db: Session,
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
    site = get_user_site_by_id(db, site_id, owner_id)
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
        existing = db.scalar(
            select(Site.id).where(Site.slug == slug, Site.id != site_id)
        )
        if existing is not None:
            raise SiteSlugConflictError("Slug site da ton tai.")
        site.slug = slug

    if domain_provided:
        if domain:
            existing_domain = db.scalar(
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
        record_audit_log(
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
        db.commit()
        db.refresh(site)
        return site
    except Exception:
        db.rollback()
        raise


def delete_site(db: Session, site_id: int, owner_id: int) -> None:
    site = get_user_site_by_id(db, site_id, owner_id)
    if site is None:
        raise SiteNotFoundError("Khong tim thay Site.")

    try:
        record_audit_log(
            db,
            user_id=owner_id,
            site_id=None,
            action="site.delete",
            entity_type="site",
            entity_id=site.id,
            old_values={"name": site.name, "slug": site.slug, "status": site.status},
        )
        db.delete(site)
        db.commit()
    except Exception:
        db.rollback()
        raise
