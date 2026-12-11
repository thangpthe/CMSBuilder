from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.content_block import ContentBlock
from app.models.media import Media
from app.models.page import Page
from app.models.site import Site
from app.schemas.content_block import validate_video_url


# Xac dinh thu muc Backend
BACKEND_DIR = Path(__file__).resolve().parents[2]

# Thu muc luu hinh anh
UPLOAD_DIR = (BACKEND_DIR / "uploads" / "images").resolve()

ALLOWED_BLOCK_TYPES = {"text", "image", "video"}


# Cac loi nghiep vu
class PageNotFoundError(Exception):
    pass


class MediaNotFoundError(Exception):
    pass


class MediaFileMissingError(Exception):
    pass


class BlockNotFoundError(Exception):
    pass


class InvalidBlockDataError(Exception):
    pass


async def _get_owned_page(db: AsyncSession, page_id: int, owner_id: int) -> Page:
    page = await db.scalar(
        select(Page)
        .join(Site, Site.id == Page.site_id)
        .where(
            Page.id == page_id,
            Site.owner_id == owner_id,
        )
    )
    if page is None:
        raise PageNotFoundError("Khong tim thay Page.")
    return page


async def _validate_site_media(db: AsyncSession, media_id: int, site_id: int) -> Media:
    media = await db.scalar(
        select(Media).where(
            Media.id == media_id,
            Media.site_id == site_id,
        )
    )
    if media is None:
        raise MediaNotFoundError("Khong tim thay hinh anh trong Site nay.")

    image_path = (BACKEND_DIR / media.file_path).resolve()
    try:
        image_path.relative_to(UPLOAD_DIR)
    except ValueError:
        raise MediaFileMissingError("Duong dan hinh anh khong hop le.")

    if not image_path.is_file():
        raise MediaFileMissingError("File hinh anh khong ton tai tren Backend.")

    return media


async def _validate_and_normalize_block_payload(
    db: AsyncSession,
    *,
    site_id: int,
    block_type: str,
    content: str | None,
    media_id: int | None,
) -> tuple[str | None, int | None, Media | None]:
    if block_type not in ALLOWED_BLOCK_TYPES:
        raise InvalidBlockDataError("Loai block khong hop le.")

    if block_type == "image":
        if media_id is None:
            raise InvalidBlockDataError("media_id la bat buoc doi voi Image Block.")
        media = await _validate_site_media(db, media_id, site_id)
        return content, media.id, media

    if media_id is not None:
        raise InvalidBlockDataError(
            f"Block loai '{block_type}' khong duoc phep gan media_id."
        )

    if block_type == "video":
        try:
            validated_url = validate_video_url(content)
        except ValueError as err:
            raise InvalidBlockDataError(str(err))
        return validated_url, None, None

    # block_type == "text"
    return (content if content is not None else ""), None, None


# Tao Image Block va lien ket voi Media (giu tuong thich nguoc)
async def create_image_block(
    db: AsyncSession,
    page_id: int,
    owner_id: int,
    media_id: int,
    order_index: int = 0,
) -> tuple[ContentBlock, Media]:
    block, media = await create_block(
        db=db,
        page_id=page_id,
        owner_id=owner_id,
        block_type="image",
        content=None,
        media_id=media_id,
        order_index=order_index,
    )
    assert media is not None
    return block, media


# Tao ContentBlock moi (text | image | video)
async def create_block(
    db: AsyncSession,
    page_id: int,
    owner_id: int,
    block_type: str,
    content: str | None = None,
    media_id: int | None = None,
    order_index: int | None = None,
) -> tuple[ContentBlock, Media | None]:
    page = await _get_owned_page(db, page_id, owner_id)

    stored_content, stored_media_id, media = await _validate_and_normalize_block_payload(
        db,
        site_id=page.site_id,
        block_type=block_type,
        content=content,
        media_id=media_id,
    )

    if order_index is None:
        max_order = await db.scalar(
            select(func.max(ContentBlock.order_index)).where(
                ContentBlock.page_id == page.id
            )
        )
        order_index = (max_order + 1) if max_order is not None else 0

    new_block = ContentBlock(
        page_id=page.id,
        site_id=page.site_id,
        type=block_type,
        content=stored_content,
        media_id=stored_media_id,
        order_index=order_index,
    )

    try:
        db.add(new_block)
        await db.flush()
        await db.refresh(new_block)
        await db.commit()
        return new_block, media

    except Exception:
        await db.rollback()
        raise


# Lay danh sach ContentBlock cua Page theo thu tu
async def get_page_blocks(
    db: AsyncSession,
    page_id: int,
    owner_id: int,
) -> list[ContentBlock]:
    await _get_owned_page(db, page_id, owner_id)

    statement = (
        select(ContentBlock)
        .options(selectinload(ContentBlock.media))
        .where(ContentBlock.page_id == page_id)
        .order_by(ContentBlock.order_index.asc(), ContentBlock.id.asc())
    )
    return list((await db.scalars(statement)).all())


# Cap nhat ContentBlock
async def update_block(
    db: AsyncSession,
    page_id: int,
    block_id: int,
    owner_id: int,
    content: str | None = None,
    media_id: int | None = None,
    order_index: int | None = None,
    content_provided: bool = False,
    media_id_provided: bool = False,
    order_index_provided: bool = False,
) -> ContentBlock:
    page = await _get_owned_page(db, page_id, owner_id)

    block = await db.scalar(
        select(ContentBlock)
        .options(selectinload(ContentBlock.media))
        .where(
            ContentBlock.id == block_id,
            ContentBlock.page_id == page_id,
        )
    )
    if block is None:
        raise BlockNotFoundError("Khong tim thay ContentBlock.")

    next_content = content if content_provided else block.content
    next_media_id = media_id if media_id_provided else block.media_id

    if block.type == "image" and media_id_provided and media_id is None:
        raise InvalidBlockDataError(
            "Image Block bat buoc phai co media_id hop le, khong duoc cap nhat media_id = null."
        )

    validated_content, validated_media_id, _ = await _validate_and_normalize_block_payload(
        db,
        site_id=page.site_id,
        block_type=block.type,
        content=next_content,
        media_id=next_media_id,
    )

    block.content = validated_content
    block.media_id = validated_media_id

    if order_index_provided and order_index is not None:
        block.order_index = order_index

    try:
        await db.commit()
        await db.refresh(block)
        refreshed = await db.scalar(
            select(ContentBlock)
            .options(selectinload(ContentBlock.media))
            .where(ContentBlock.id == block.id)
        )
        return refreshed or block

    except Exception:
        await db.rollback()
        raise


# Xoa ContentBlock
async def delete_block(
    db: AsyncSession,
    page_id: int,
    block_id: int,
    owner_id: int,
) -> None:
    await _get_owned_page(db, page_id, owner_id)

    block = await db.scalar(
        select(ContentBlock).where(
            ContentBlock.id == block_id,
            ContentBlock.page_id == page_id,
        )
    )
    if block is None:
        raise BlockNotFoundError("Khong tim thay ContentBlock.")

    try:
        await db.delete(block)
        await db.commit()

    except Exception:
        await db.rollback()
        raise


# Sap xep lai thu tu ContentBlock
async def reorder_blocks(
    db: AsyncSession,
    page_id: int,
    owner_id: int,
    block_ids: list[int],
) -> list[ContentBlock]:
    await _get_owned_page(db, page_id, owner_id)

    blocks = list(
        (await db.scalars(
            select(ContentBlock)
            .where(ContentBlock.page_id == page_id)
            .order_by(ContentBlock.order_index.asc(), ContentBlock.id.asc())
        )).all()
    )
    block_map = {block.id: block for block in blocks}

    for bid in block_ids:
        if bid not in block_map:
            raise BlockNotFoundError(
                f"Khong tim thay ContentBlock voi id={bid} trong Page nay."
            )

    seen: set[int] = set()
    ordered_ids: list[int] = []
    for bid in block_ids:
        if bid not in seen:
            seen.add(bid)
            ordered_ids.append(bid)

    for block in blocks:
        if block.id not in seen:
            ordered_ids.append(block.id)

    for index, bid in enumerate(ordered_ids):
        block_map[bid].order_index = index

    try:
        await db.commit()
        return await get_page_blocks(db, page_id, owner_id)

    except Exception:
        await db.rollback()
        raise


async def bulk_sync_blocks(
    db: AsyncSession,
    page_id: int,
    owner_id: int,
    block_items: list[dict],
) -> list[ContentBlock]:
    page = await _get_owned_page(db, page_id, owner_id)

    existing_blocks = list(
        (await db.scalars(
            select(ContentBlock)
            .options(selectinload(ContentBlock.media))
            .where(ContentBlock.page_id == page.id)
        )).all()
    )
    existing_map = {block.id: block for block in existing_blocks}

    referenced_ids: set[int] = set()

    try:
        for idx, item in enumerate(block_items):
            block_id = item.get("id")
            block_type = item.get("type", "text")
            content = item.get("content")
            media_id = item.get("media_id")
            order_index = item.get("order_index", idx)

            if order_index < 0:
                raise InvalidBlockDataError("order_index phai >= 0.")

            stored_content, stored_media_id, _ = await _validate_and_normalize_block_payload(
                db,
                site_id=page.site_id,
                block_type=block_type,
                content=content,
                media_id=media_id,
            )

            if block_id is not None and block_id in existing_map:
                referenced_ids.add(block_id)
                block = existing_map[block_id]
                block.type = block_type
                block.content = stored_content
                block.media_id = stored_media_id
                block.order_index = order_index
            else:
                new_block = ContentBlock(
                    page_id=page.id,
                    site_id=page.site_id,
                    type=block_type,
                    content=stored_content,
                    media_id=stored_media_id,
                    order_index=order_index,
                )
                db.add(new_block)
        for old_block in existing_blocks:
            if old_block.id not in referenced_ids:
                await db.delete(old_block)
        await db.commit()
        return await get_page_blocks(db, page_id, owner_id)

    except Exception:
        await db.rollback()
        raise


