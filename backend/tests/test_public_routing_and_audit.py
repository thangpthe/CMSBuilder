from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog


def test_public_routing_same_slug_domain_spoofing_and_audit_logs(
    client: TestClient,
    db_session: Session,
    make_user,
):
    tok_a, user_a = make_user("pytest_pub_a")
    tok_b, _ = make_user("pytest_pub_b")

    site_a = client.post(
        "/api/sites",
        headers={"Authorization": f"Bearer {tok_a}"},
        json={"name": "Site A", "slug": "site-a-pub", "domain": "site-a.example.test"},
    ).json()
    site_b = client.post(
        "/api/sites",
        headers={"Authorization": f"Bearer {tok_b}"},
        json={"name": "Site B", "slug": "site-b-pub", "domain": "site-b.example.test"},
    ).json()

    # Both sites create and publish a page with the exact same slug "home"
    page_a = client.post(
        "/api/pages",
        headers={"Authorization": f"Bearer {tok_a}"},
        json={"site_id": site_a["id"], "title": "Home of Site A", "slug": "home"},
    ).json()
    assert client.post(f"/api/pages/{page_a['id']}/publish", headers={"Authorization": f"Bearer {tok_a}"}).status_code == 200

    page_b = client.post(
        "/api/pages",
        headers={"Authorization": f"Bearer {tok_b}"},
        json={"site_id": site_b["id"], "title": "Home of Site B", "slug": "home"},
    ).json()
    assert client.post(f"/api/pages/{page_b['id']}/publish", headers={"Authorization": f"Bearer {tok_b}"}).status_code == 200

    # Site-scoped URLs resolve distinct pages for the same slug "home"
    res_a = client.get("/api/public/sites/site-a-pub/pages/home")
    assert res_a.status_code == 200
    assert res_a.json()["id"] == page_a["id"]
    assert res_a.json()["title"] == "Home of Site A"
    assert res_a.json()["site_slug"] == "site-a-pub"
    assert res_a.json()["owner_id"] == user_a["id"]

    res_b = client.get("/api/public/sites/site-b-pub/pages/home")
    assert res_b.status_code == 200
    assert res_b.json()["id"] == page_b["id"]
    assert res_b.json()["title"] == "Home of Site B"
    assert res_b.json()["site_slug"] == "site-b-pub"

    # Untrusted ?domain= query param must NOT override or spoof another site
    spoof_res = client.get("/api/public/sites/site-a-pub/pages/home?domain=site-b.example.test")
    assert spoof_res.status_code == 200
    assert spoof_res.json()["id"] == page_a["id"]

    # Verified HTTP Host header resolves strictly to the matching site
    host_res = client.get("/api/public/pages/home", headers={"Host": "site-a.example.test"})
    assert host_res.status_code == 200
    assert host_res.json()["id"] == page_a["id"]

    # Host header mismatch against a different site_slug must be rejected (404)
    mismatch_res = client.get(
        "/api/public/sites/site-b-pub/pages/home",
        headers={"Host": "site-a.example.test"},
    )
    assert mismatch_res.status_code == 404

    # Non-existent page returns 404
    assert client.get("/api/public/sites/site-a-pub/pages/does-not-exist").status_code == 404

    # Suspending Site B hides its public pages
    assert (
        client.put(
            f"/api/sites/{site_b['id']}",
            headers={"Authorization": f"Bearer {tok_b}"},
            json={"status": "suspended"},
        ).status_code
        == 200
    )
    assert client.get("/api/public/sites/site-b-pub/pages/home").status_code == 404
    pub_list = client.get("/api/public/pages?site_slug=site-b-pub").json()
    assert pub_list["total"] == 0

    # Audit logs recorded for site & page mutations
    logs = list(db_session.scalars(select(AuditLog).where(AuditLog.site_id == site_a["id"])).all())
    actions = {log.action for log in logs}
    assert {"site.create", "page.create", "page.publish"}.issubset(actions)
