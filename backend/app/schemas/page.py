from datetime import datetime
import re
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


SLUG_REGEX = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def _normalize_and_validate_slug(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip().lower().lstrip("/")
    if not cleaned:
        return None
    if not SLUG_REGEX.match(cleaned):
        raise ValueError(
            "Slug chi duoc chua chu thuong, so va dau gach ngang."
        )
    return cleaned


# Du lieu Frontend gui de tao Page
class PageCreateRequest(BaseModel):

    site_id: int | None = Field(default=None, gt=0)

    title: str = Field(min_length=1, max_length=255)

    description: str | None = Field(
        default=None,
        max_length=2000
    )

    slug: str | None = Field(default=None, max_length=255)

    @field_validator("title")
    @classmethod
    def validate_title(cls, value):
        value = value.strip()

        if not value:
            raise ValueError("Tieu de trang khong duoc de trong.")

        return value

    @field_validator("slug")
    @classmethod
    def validate_slug(cls, value: str | None) -> str | None:
        return _normalize_and_validate_slug(value)


# Du lieu Frontend gui de cap nhat Page
class PageUpdateRequest(BaseModel):

    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    slug: str | None = Field(default=None, max_length=255)
    status: Literal["draft", "published"] | None = None

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Tieu de trang khong duoc de trong.")
        return value

    @field_validator("slug")
    @classmethod
    def validate_slug(cls, value: str | None) -> str | None:
        return _normalize_and_validate_slug(value)


# Response thong tin Page
class PageResponse(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: int
    site_id: int
    owner_id: int | None = None
    title: str
    description: str | None
    slug: str | None
    status: str
    created_at: datetime
    updated_at: datetime
    published_at: datetime | None


# Response danh sach Page
class PageListResponse(BaseModel):

    items: list[PageResponse]
    total: int
    skip: int
    limit: int


# Thong tin tung ContentBlock trong Page
class PageBlockResponse(BaseModel):
    id: int
    page_id: int
    site_id: int | None = None
    type: str
    content: str | None
    media_id: int | None
    order_index: int

    # Thong tin hinh anh (None neu khong phai Image Block)
    url: str | None = None
    original_filename: str | None = None
    mime_type: str | None = None
    size_bytes: int | None = None

    created_at: datetime
    updated_at: datetime


# Response Page kem danh sach ContentBlock
class PageDetailResponse(PageResponse):
    blocks: list[PageBlockResponse]


# Response cho danh sach Public Page
class PublicPageSummaryResponse(BaseModel):
    id: int
    site_id: int | None = None
    site_slug: str | None = None
    owner_id: int | None = None
    title: str
    description: str | None = None
    slug: str
    status: str = "published"
    published_at: datetime | None = None
    author_name: str | None = None
    blocks_count: int = 0


class PublicPageListResponse(BaseModel):
    items: list[PublicPageSummaryResponse]
    total: int
    skip: int = 0
    limit: int = 50


# Response cho Public Page
class PublicPageResponse(BaseModel):

    id: int
    site_id: int | None = None
    site_slug: str | None = None
    owner_id: int | None = None
    title: str
    description: str | None = None
    slug: str
    status: str
    published_at: datetime | None = None
    author_name: str | None = None

    # Danh sach ContentBlock
    blocks: list[PageBlockResponse]


# Response cho PageVersion
class PageVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    page_id: int
    site_id: int
    version_number: int
    title: str
    description: str | None
    slug: str | None
    status: str
    snapshot: dict[str, Any]
    created_by: int | None
    restore_of_version_id: int | None
    created_at: datetime


class PageVersionListResponse(BaseModel):
    items: list[PageVersionResponse]
    total: int
