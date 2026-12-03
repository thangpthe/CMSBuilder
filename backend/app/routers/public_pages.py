import logging

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Request,
    status,
)
from sqlalchemy.orm import Session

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


router = APIRouter(
    prefix="/api/public/pages",
    tags=["Public Pages"],
)


def build_public_media_url(request: Request, media) -> str:
    return str(request.base_url).rstrip("/") + "/" + media.file_path


# API lay danh sach tat ca cac Page da Publish tu cac Site dang active
@router.get(
    "",
    response_model=PublicPageListResponse,
    summary="Lay danh sach tat ca cac trang da xuat ban cua toan bo nguoi dung",
)
def list_public_pages_api(
    site_id: int | None = Query(default=None, gt=0),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    pages, total = get_all_published_pages(
        db=db,
        skip=skip,
        limit=limit,
        site_id=site_id,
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
                else "Tác giả"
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


# API lay Public Page theo Slug (ho tro loc theo site_slug hoac domain)
@router.get(
    "/{slug}",
    response_model=PublicPageResponse,
)
def get_public_page_api(
    slug: str,
    request: Request,
    site_slug: str | None = Query(default=None),
    domain: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    page = get_published_page_by_slug(
        db=db,
        slug=slug,
        site_slug=site_slug,
        domain=domain,
    )

    if page is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Khong tim thay Public Page.",
        )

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
        slug=page.slug or slug,
        status=page.status,
        published_at=page.published_at,
        author_name=(
            page.site.owner.username
            if page.site and page.site.owner
            else "CMSBuilder"
        ),
        blocks=blocks_response,
    )
