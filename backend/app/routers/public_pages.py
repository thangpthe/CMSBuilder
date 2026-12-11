import logging
import os

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Request,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.page import (
    PageBlockResponse,
    PublicPageListResponse,
    PublicPageResponse,
    PublicPageSummaryResponse,
)
from app.services.page_service import (
    get_all_published_pages,
    get_published_page_by_slug,
)


logger = logging.getLogger(__name__)

_DEFAULT_PLATFORM_HOSTS = {"localhost", "127.0.0.1", "testserver", "cmsbuilder.vn"}
_EXTRA_PLATFORM_HOSTS = {
    h.strip().lower()
    for h in os.getenv("PLATFORM_HOSTS", "").split(",")
    if h.strip()
}
PLATFORM_HOSTS = _DEFAULT_PLATFORM_HOSTS | _EXTRA_PLATFORM_HOSTS


router = APIRouter(
    prefix="/api/public",
    tags=["Public Pages"],
)


def build_public_media_url(request: Request, media) -> str:
    return str(request.base_url).rstrip("/") + "/" + media.file_path


def _extract_verified_host_domain(request: Request) -> str | None:
    """Extract custom domain from the HTTP Host header (never from untrusted query params)."""
    raw_host = request.headers.get("host", "")
    hostname = raw_host.split(":")[0].strip().lower().rstrip(".")
    if not hostname or hostname in PLATFORM_HOSTS:
        return None
    return hostname


def _serialize_public_page(request: Request, page, fallback_slug: str) -> PublicPageResponse:
    blocks_response = []
    for block in page.content_blocks:
        image_url = None
        original_filename = None
        mime_type = None
        size_bytes = None

        if block.type == "image" and block.media is not None:
            media = block.media
            image_url = build_public_media_url(request, media)
            original_filename = media.original_filename
            mime_type = media.mime_type
            size_bytes = media.size_bytes

        blocks_response.append(
            PageBlockResponse(
                id=block.id,
                page_id=block.page_id,
                site_id=block.site_id,
                type=block.type,
                content=block.content,
                media_id=block.media_id,
                order_index=block.order_index,
                url=image_url,
                original_filename=original_filename,
                mime_type=mime_type,
                size_bytes=size_bytes,
                created_at=block.created_at,
                updated_at=block.updated_at,
            )
        )

    return PublicPageResponse(
        id=page.id,
        site_id=page.site_id,
        site_slug=page.site.slug if page.site else None,
        owner_id=page.site.owner_id if page.site else None,
        title=page.title,
        description=page.description,
        slug=page.slug or fallback_slug,
        status=page.status,
        published_at=page.published_at,
        author_name=(
            page.site.owner.username
            if page.site and page.site.owner
            else "CMSBuilder"
        ),
        blocks=blocks_response,
    )


# API lay danh sach tat ca cac Page da Publish tu cac Site dang active
@router.get(
    "/pages",
    response_model=PublicPageListResponse,
    summary="Lay danh sach tat ca cac trang da xuat ban cua toan bo nguoi dung",
)
async def list_public_pages_api(
    site_id: int | None = Query(default=None, gt=0),
    site_slug: str | None = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    pages, total = await get_all_published_pages(
        db=db,
        skip=skip,
        limit=limit,
        site_id=site_id,
        site_slug=site_slug,
    )

    items = [
        PublicPageSummaryResponse(
            id=page.id,
            site_id=page.site_id,
            site_slug=page.site.slug if page.site else None,
            owner_id=page.site.owner_id if page.site else None,
            title=page.title,
            description=page.description,
            slug=page.slug or f"page-{page.id}",
            status=page.status,
            published_at=page.published_at,
            author_name=(
                page.site.owner.username
                if page.site and page.site.owner
                else "TÃ¡c giáº£"
            ),
            blocks_count=len(page.content_blocks) if page.content_blocks else 0,
        )
        for page in pages
    ]

    return PublicPageListResponse(
        items=items,
        total=total,
        skip=skip,
        limit=limit,
    )


# API lay Public Page theo Site Slug va Page Slug (/api/public/sites/{site_slug}/pages/{slug})
@router.get(
    "/sites/{site_slug}/pages/{slug}",
    response_model=PublicPageResponse,
)
async def get_site_public_page_api(
    site_slug: str,
    slug: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    host_domain = _extract_verified_host_domain(request)
    page = await get_published_page_by_slug(
        db=db,
        slug=slug,
        site_slug=site_slug,
        host_domain=host_domain,
    )

    if page is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Khong tim thay Public Page.",
        )

    return _serialize_public_page(request, page, slug)


# API lay Public Page theo Slug (tuong thich nguoc, ho tro ?site_slug=... va Host header)
@router.get(
    "/pages/{slug}",
    response_model=PublicPageResponse,
)
async def get_public_page_api(
    slug: str,
    request: Request,
    site_slug: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    host_domain = _extract_verified_host_domain(request)
    page = await get_published_page_by_slug(
        db=db,
        slug=slug,
        site_slug=site_slug,
        host_domain=host_domain,
    )

    if page is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Khong tim thay Public Page.",
        )

    return _serialize_public_page(request, page, slug)


