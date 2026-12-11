from fastapi.testclient import TestClient


def test_auth_register_login_me_and_logout_revocation(client: TestClient, make_user):
    # Unauthenticated request must return 401
    assert client.get("/api/sites").status_code == 401

    token, user = make_user("pytest_auth_user")
    assert user["username"] == "pytest_auth_user"

    # Valid token can access /api/auth/me
    me_res = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == 200
    assert me_res.json()["username"] == "pytest_auth_user"

    # page_admin cannot access system_admin /api/users endpoint -> 403
    users_res = client.get("/api/users", headers={"Authorization": f"Bearer {token}"})
    assert users_res.status_code == 403

    # Logout revokes token -> subsequent /api/auth/me returns 401
    logout_res = client.post("/api/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert logout_res.status_code == 200

    me_after = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_after.status_code == 401
