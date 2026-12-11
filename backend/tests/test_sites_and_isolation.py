from fastapi.testclient import TestClient


def test_multi_site_ownership_and_cross_site_isolation(client: TestClient, make_user, upload_test_png):
    tok_a, user_a = make_user("pytest_owner_a")
    tok_b, _ = make_user("pytest_owner_b")

    # User A creates two sites
    s1 = client.post(
        "/api/sites",
        headers={"Authorization": f"Bearer {tok_a}"},
        json={"name": "Site Alpha", "slug": "pytest-alpha", "domain": "alpha.pytest.local"},
    )
    assert s1.status_code == 201, s1.text
    site1 = s1.json()
    assert site1["owner_id"] == user_a["id"]

    s2 = client.post(
        "/api/sites",
        headers={"Authorization": f"Bearer {tok_a}"},
        json={"name": "Site Beta", "slug": "pytest-beta"},
    )
    assert s2.status_code == 201, s2.text
    site2 = s2.json()

    # User A lists both sites
    list_a = client.get("/api/sites", headers={"Authorization": f"Bearer {tok_a}"})
    assert list_a.status_code == 200
    assert list_a.json()["total"] == 2

    # User B cannot read, update, or delete User A's site
    assert client.get(f"/api/sites/{site1['id']}", headers={"Authorization": f"Bearer {tok_b}"}).status_code == 404
    assert (
        client.put(
            f"/api/sites/{site1['id']}",
            headers={"Authorization": f"Bearer {tok_b}"},
            json={"name": "Hijacked"},
        ).status_code
        == 404
    )
    assert client.delete(f"/api/sites/{site1['id']}", headers={"Authorization": f"Bearer {tok_b}"}).status_code == 404

    # User A creates a page in Site 1 and Site 2
    p1 = client.post(
        "/api/pages",
        headers={"Authorization": f"Bearer {tok_a}"},
        json={"site_id": site1["id"], "title": "Page S1"},
    ).json()
    p2 = client.post(
        "/api/pages",
        headers={"Authorization": f"Bearer {tok_a}"},
        json={"site_id": site2["id"], "title": "Page S2"},
    ).json()

    # User B cannot update or delete User A's page
    assert (
        client.put(
            f"/api/pages/{p1['id']}",
            headers={"Authorization": f"Bearer {tok_b}"},
            json={"title": "Hijacked"},
        ).status_code
        == 404
    )
    assert client.delete(f"/api/pages/{p1['id']}", headers={"Authorization": f"Bearer {tok_b}"}).status_code == 404

    # Cross-site Media attachment must be rejected (Site 1 media on Site 2 page -> 404)
    media1 = upload_test_png(tok_a, site_id=site1["id"])
    cross_blk = client.post(
        f"/api/pages/{p2['id']}/blocks",
        headers={"Authorization": f"Bearer {tok_a}"},
        json={"type": "image", "media_id": media1["id"]},
    )
    assert cross_blk.status_code == 404
