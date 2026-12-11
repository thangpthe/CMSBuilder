from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.media import Media
from app.models.page_version_media import PageVersionMedia


def test_media_crud_version_protection_and_content_blocks_bulk_sync(
    client: TestClient,
    db_session: Session,
    make_user,
    upload_test_png,
):
    tok_a, _ = make_user("pytest_media_user")
    tok_b, _ = make_user("pytest_media_other")

    site = client.post(
        "/api/sites",
        headers={"Authorization": f"Bearer {tok_a}"},
        json={"name": "Media Site", "slug": "pytest-media-site"},
    ).json()

    media = upload_test_png(tok_a, site_id=site["id"])
    assert media["site_id"] == site["id"]

    # Retrieval & isolation
    assert client.get(f"/api/media/{media['id']}", headers={"Authorization": f"Bearer {tok_a}"}).status_code == 200
    assert client.get(f"/api/media/{media['id']}", headers={"Authorization": f"Bearer {tok_b}"}).status_code == 404

    page = client.post(
        "/api/pages",
        headers={"Authorization": f"Bearer {tok_a}"},
        json={"site_id": site["id"], "title": "Media Page"},
    ).json()

    # Invalid block payload (text + media_id -> 422)
    bad_blk = client.post(
        f"/api/pages/{page['id']}/blocks",
        headers={"Authorization": f"Bearer {tok_a}"},
        json={"type": "text", "content": "bad", "media_id": media["id"]},
    )
    assert bad_blk.status_code == 422

    # Bulk sync valid blocks
    sync_ok = client.put(
        f"/api/pages/{page['id']}/blocks/sync",
        headers={"Authorization": f"Bearer {tok_a}"},
        json={
            "blocks": [
                {"type": "text", "content": "Intro", "order_index": 0},
                {"type": "image", "media_id": media["id"], "order_index": 1},
                {"type": "video", "content": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "order_index": 2},
            ]
        },
    )
    assert sync_ok.status_code == 200
    assert len(sync_ok.json()["blocks"]) == 3

    # Atomic rollback in bulk_sync when one block is invalid
    sync_bad = client.put(
        f"/api/pages/{page['id']}/blocks/sync",
        headers={"Authorization": f"Bearer {tok_a}"},
        json={
            "blocks": [
                {"type": "text", "content": "Only this", "order_index": 0},
                {"type": "text", "content": "Invalid", "media_id": media["id"], "order_index": 1},
            ]
        },
    )
    assert sync_bad.status_code == 422
    blocks_after = client.get(f"/api/pages/{page['id']}/blocks", headers={"Authorization": f"Bearer {tok_a}"}).json()
    assert len(blocks_after) == 3

    # Publish page -> creates PageVersionMedia ref protecting media from deletion
    assert client.post(f"/api/pages/{page['id']}/publish", headers={"Authorization": f"Bearer {tok_a}"}).status_code == 200
    pvm = db_session.scalar(select(PageVersionMedia).where(PageVersionMedia.media_id == media["id"]))
    assert pvm is not None

    media_row = db_session.scalar(select(Media).where(Media.id == media["id"]))
    assert media_row is not None
    try:
        db_session.delete(media_row)
        db_session.flush()
        raise AssertionError("Expected IntegrityError when deleting media referenced by PageVersionMedia")
    except IntegrityError:
        db_session.rollback()
