from datetime import datetime
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


SITE_SLUG_REGEX = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def _normalize_site_slug(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip().lower().strip("/")
    if not cleaned:
        return None
    if not SITE_SLUG_REGEX.match(cleaned):
        raise ValueError("Slug site chi duoc chua chu thuong, so va dau gach ngang.")
    return cleaned


def _normalize_domain(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip().lower().rstrip(".")
    return cleaned or None


class SiteCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    slug: str | None = Field(default=None, max_length=100)
    domain: str | None = Field(default=None, max_length=255)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Ten site khong duoc de trong.")
        return cleaned

    @field_validator("slug")
    @classmethod
    def validate_slug(cls, value: str | None) -> str | None:
        return _normalize_site_slug(value)

    @field_validator("domain")
    @classmethod
    def validate_domain(cls, value: str | None) -> str | None:
        return _normalize_domain(value)


class SiteUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    slug: str | None = Field(default=None, max_length=100)
    domain: str | None = Field(default=None, max_length=255)
    status: Literal["active", "suspended", "archived"] | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Ten site khong duoc de trong.")
        return cleaned

    @field_validator("slug")
    @classmethod
    def validate_slug(cls, value: str | None) -> str | None:
        return _normalize_site_slug(value)

    @field_validator("domain")
    @classmethod
    def validate_domain(cls, value: str | None) -> str | None:
        return _normalize_domain(value)


class SiteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    owner_id: int
    name: str
    slug: str
    domain: str | None
    status: str
    created_at: datetime
    updated_at: datetime


class SiteListResponse(BaseModel):
    items: list[SiteResponse]
    total: int
    skip: int
    limit: int
