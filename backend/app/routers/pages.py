from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Request,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.page import Page
from app.models.user import User
from app.schemas.page import (
    PageBlockResponse,
    PageCreateRequest,
    PageDetailResponse,
    PageListResponse,
    PageResponse,
    PageUpdateRequest,
    PageVersionListResponse,
    PageVersionResponse,
)
from app.services.page_service import (
    PageNotFoundError,
    SlugConflictError,
    create_page,
    delete_page,
    get_user_page_by_id,
    get_user_pages,
    publish_page,
    unpublish_page,
    update_page,
)
from app.services.page_version_service import (
    PageVersionMediaMissingError,
    PageVersionNotFoundError,
    get_page_versions,
    restore_page_version,
)
from app.services.site_service import SiteNotFoundError


router = APIRouter(
    prefix="/api/pages",
    tags=["Pages"],
)


def build_media_url(request: Request, media) -> str:
    return str(request.base_url).rstrip("/") + "/" + media.file_path


def _serialize_page_response(page: Page) -> PageResponse:
    return PageResponse(
        id=page.id,
        site_id=page.site_id,
        owner_id=page.site.owner_id if page.site else None,
        title=page.title,
        description=page.description,
        slug=page.slug,
        status=page.status,
        created_at=page.created_at,
        updated_at=page.updated_at,
        published_at=page.published_at,
    )


# API tao Page
@router.post(
    "",
    response_model=PageResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_page_api(
    page_data: PageCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        page = await create_page(
            db=db,
            owner_id=current_user.id,
            title=page_data.title,
            description=page_data.description,
            slug=page_data.slug,
            site_id=page_data.site_id,
        )
        return _serialize_page_response(page)
    except SiteNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        )
    except SlugConflictError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        )


# API lay danh sach Page
@router.get(
    "",
    response_model=PageListResponse,
)
async def list_pages_api(
    site_id: int | None = Query(default=None, gt=0),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items, total = await get_user_pages(
        db=db,
        owner_id=current_user.id,
        skip=skip,
        limit=limit,
        site_id=site_id,
    )

    return PageListResponse(
        items=[_serialize_page_response(p) for p in items],
        total=total,
        skip=skip,
        limit=limit,
    )


# API lay Page kem danh sach ContentBlock
@router.get(
    "/{page_id}",
    response_model=PageDetailResponse,
)
async def get_page_detail_api(
    page_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    page = await get_user_page_by_id(
        db=db,
        page_id=page_id,
        owner_id=current_user.id,
    )

    if page is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Khong tim thay Page.",
        )

    blocks_response = []
    for block in page.content_blocks:
        image_url = None
        original_filename = None
        mime_type = None
        size_bytes = None

        if block.type == "image" and block.media is not None:
            media = block.media
            image_url = build_media_url(request, media)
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

    return PageDetailResponse(
        id=page.id,
        site_id=page.site_id,
        owner_id=page.site.owner_id if page.site else None,
        title=page.title,
        description=page.description,
        slug=page.slug,
        status=page.status,
        created_at=page.created_at,
        updated_at=page.updated_at,
        published_at=page.published_at,
        blocks=blocks_response,
    )


# API Publish Page
@router.post(
    "/{page_id}/publish",
    response_model=PageResponse,
)
async def publish_page_api(
    page_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        page = await publish_page(
            db=db,
            page_id=page_id,
            owner_id=current_user.id,
        )
        return _serialize_page_response(page)
    except PageNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        )


# API cap nhat thong tin Page
@router.put(
    "/{page_id}",
    response_model=PageResponse,
)
async def update_page_api(
    page_id: int,
    page_data: PageUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    fields_set = page_data.model_fields_set

    try:
        page = await update_page(
            db=db,
            page_id=page_id,
            owner_id=current_user.id,
            title=page_data.title,
            description=page_data.description,
            slug=page_data.slug,
            status=page_data.status,
            description_provided="description" in fields_set,
            slug_provided="slug" in fields_set,
        )
        return _serialize_page_response(page)
    except PageNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        )
    except SlugConflictError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        )


# API xoa Page
@router.delete(
    "/{page_id}",
    status_code=status.HTTP_200_OK,
)
async def delete_page_api(
    page_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        await delete_page(
            db=db,
            page_id=page_id,
            owner_id=current_user.id,
        )
        return {
            "success": True,
            "message": "ÄÃ£ xÃ³a trang thÃ nh cÃ´ng",
        }
    except PageNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        )


# API Unpublish Page
@router.post(
    "/{page_id}/unpublish",
    response_model=PageResponse,
)
async def unpublish_page_api(
    page_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        page = await unpublish_page(
            db=db,
            page_id=page_id,
            owner_id=current_user.id,
        )
        return _serialize_page_response(page)
    except PageNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        )


# API lay lich su phien ban cua Page
@router.get(
    "/{page_id}/versions",
    response_model=PageVersionListResponse,
)
async def list_page_versions_api(
    page_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    versions = await get_page_versions(db=db, page_id=page_id, owner_id=current_user.id)
    if versions is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Khong tim thay Page.",
        )
    return PageVersionListResponse(
        items=[PageVersionResponse.model_validate(v) for v in versions],
        total=len(versions),
    )


# API khoi phuc mot phien ban lich su (tao phien ban moi)
@router.post(
    "/{page_id}/versions/{version_id}/restore",
    response_model=PageResponse,
)
async def restore_page_version_api(
    page_id: int,
    version_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        page = await restore_page_version(
            db=db,
            page_id=page_id,
            version_id=version_id,
            owner_id=current_user.id,
        )
        return _serialize_page_response(page)
    except PageVersionNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        )
    except PageVersionMediaMissingError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        )


