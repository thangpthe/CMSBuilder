from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.site import (
    SiteCreateRequest,
    SiteListResponse,
    SiteResponse,
    SiteUpdateRequest,
)
from app.services.site_service import (
    SiteDomainConflictError,
    SiteNotFoundError,
    SiteSlugConflictError,
    create_site,
    delete_site,
    get_user_site_by_id,
    get_user_sites,
    update_site,
)


router = APIRouter(
    prefix="/api/sites",
    tags=["Sites"],
)


@router.post(
    "",
    response_model=SiteResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_site_api(
    payload: SiteCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return create_site(
            db=db,
            owner_id=current_user.id,
            name=payload.name,
            slug=payload.slug,
            domain=payload.domain,
        )
    except (SiteSlugConflictError, SiteDomainConflictError) as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        )


@router.get(
    "",
    response_model=SiteListResponse,
)
def list_sites_api(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items, total = get_user_sites(
        db=db,
        owner_id=current_user.id,
        skip=skip,
        limit=limit,
    )
    return SiteListResponse(items=items, total=total, skip=skip, limit=limit)


@router.get(
    "/{site_id}",
    response_model=SiteResponse,
)
def get_site_detail_api(
    site_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    site = get_user_site_by_id(db=db, site_id=site_id, owner_id=current_user.id)
    if site is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Khong tim thay Site.",
        )
    return site


@router.put(
    "/{site_id}",
    response_model=SiteResponse,
)
def update_site_api(
    site_id: int,
    payload: SiteUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    fields_set = payload.model_fields_set
    try:
        return update_site(
            db=db,
            site_id=site_id,
            owner_id=current_user.id,
            name=payload.name,
            slug=payload.slug,
            domain=payload.domain,
            status=payload.status,
            slug_provided="slug" in fields_set,
            domain_provided="domain" in fields_set,
        )
    except SiteNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        )
    except (SiteSlugConflictError, SiteDomainConflictError) as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error),
        )


@router.delete(
    "/{site_id}",
    status_code=status.HTTP_200_OK,
)
def delete_site_api(
    site_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        delete_site(db=db, site_id=site_id, owner_id=current_user.id)
        return {"success": True, "message": "Da xoa Site thanh cong"}
    except SiteNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error),
        )
