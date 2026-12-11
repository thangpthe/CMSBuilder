from fastapi.testclient import TestClient


def test_page_crud_publish_unpublish_version_and_restore(client: TestClient, make_user):
    tok_a, user_a = make_user("pytest_page_user")
    site = client.post(
        "/api/sites",
        headers={"Authorization": f"Bearer {tok_a}"},
        json={"name": "Editorial", "slug": "pytest-editorial"},
    ).json()

    # Create draft page (creates version 1)
    create_res = client.post(
        "/api/pages",
        headers={"Authorization": f"Bearer {tok_a}"},
        json={"site_id": site["id"], "title": "Initial Title", "description": "v1 desc"},
    )
    assert create_res.status_code == 201, create_res.text
    page = create_res.json()
    assert page["site_id"] == site["id"]
    assert page["owner_id"] == user_a["id"]
    assert page["status"] == "draft"

    # Add a text block, update title, and publish (creates version 2)
    blk_res = client.post(
        f"/api/pages/{page['id']}/blocks",
        headers={"Authorization": f"Bearer {tok_a}"},
        json={"type": "text", "content": "Paragraph in v2"},
    )
    assert blk_res.status_code == 201

    upd_res = client.put(
        f"/api/pages/{page['id']}",
        headers={"Authorization": f"Bearer {tok_a}"},
        json={"title": "Published Title"},
    )
    assert upd_res.status_code == 200 and upd_res.json()["title"] == "Published Title"

    pub_res = client.post(f"/api/pages/{page['id']}/publish", headers={"Authorization": f"Bearer {tok_a}"})
    assert pub_res.status_code == 200
    assert pub_res.json()["status"] == "published"
    assert pub_res.json()["slug"] is not None

    # Unpublish then re-publish
    unpub_res = client.post(f"/api/pages/{page['id']}/unpublish", headers={"Authorization": f"Bearer {tok_a}"})
    assert unpub_res.status_code == 200 and unpub_res.json()["status"] == "draft"
    assert client.post(f"/api/pages/{page['id']}/publish", headers={"Authorization": f"Bearer {tok_a}"}).status_code == 200

    # List versions (v1, v2, v3) and restore v1
    vers_res = client.get(f"/api/pages/{page['id']}/versions", headers={"Authorization": f"Bearer {tok_a}"})
    assert vers_res.status_code == 200
    versions = vers_res.json()["items"]
    assert len(versions) == 3
    v1 = versions[-1]
    assert v1["version_number"] == 1

    restore_res = client.post(
        f"/api/pages/{page['id']}/versions/{v1['id']}/restore",
        headers={"Authorization": f"Bearer {tok_a}"},
    )
    assert restore_res.status_code == 200
    restored_page = restore_res.json()
    assert restored_page["title"] == "Initial Title"
    assert restored_page["status"] == "draft"

    # Restoring creates version 4 with restore_of_version_id == v1.id without mutating v1..v3
    vers_after = client.get(f"/api/pages/{page['id']}/versions", headers={"Authorization": f"Bearer {tok_a}"}).json()
    assert vers_after["total"] == 4
    assert vers_after["items"][0]["version_number"] == 4
    assert vers_after["items"][0]["restore_of_version_id"] == v1["id"]

    # Delete page
    del_res = client.delete(f"/api/pages/{page['id']}", headers={"Authorization": f"Bearer {tok_a}"})
    assert del_res.status_code == 200
    assert client.get(f"/api/pages/{page['id']}", headers={"Authorization": f"Bearer {tok_a}"}).status_code == 404
