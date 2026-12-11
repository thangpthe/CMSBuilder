import io
import os
import asyncio
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool
from sqlalchemy.orm import Session

import app.models  # noqa: F401 - register all SQLAlchemy models
from app.db.session import Base, get_db
from app.main import app
from app.services.media_service import UPLOAD_DIR


DEFAULT_TEST_DB_URL = "postgresql+psycopg://postgres:restoretest@127.0.0.1:5439/cmsbuilder_test"


@pytest.fixture(scope="session")
def test_engine():
    test_db_url = os.getenv("TEST_DATABASE_URL", DEFAULT_TEST_DB_URL)
    if "neon.tech" in test_db_url.lower():
        raise RuntimeError("Refusing to run tests against Neon production database.")

    engine = create_engine(test_db_url, pool_pre_ping=True)
    Base.metadata.create_all(bind=engine)
    yield engine
    engine.dispose()


@pytest.fixture()
def db_session(test_engine) -> Generator[Session, None, None]:
    conn = test_engine.connect()
    outer_tx = conn.begin()
    session = Session(bind=conn, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        outer_tx.rollback()
        conn.close()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    test_db_url = os.getenv("TEST_DATABASE_URL", DEFAULT_TEST_DB_URL)
    async_engine = create_async_engine(
        test_db_url,
        pool_pre_ping=True,
        poolclass=NullPool,
    )
    async_session_factory = async_sessionmaker(
        async_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async def _override_get_db():
        async with async_session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        asyncio.run(async_engine.dispose())


@pytest.fixture()
def make_user(client: TestClient):
    def _make_user(username: str, password: str = "Password123!") -> tuple[str, dict]:
        reg_res = client.post(
            "/api/auth/register",
            json={"username": username, "password": password},
        )
        assert reg_res.status_code == 201, reg_res.text
        login_res = client.post(
            "/api/auth/login",
            json={"identifier": username, "password": password},
        )
        assert login_res.status_code == 200, login_res.text
        data = login_res.json()
        return data["access_token"], data["user"]

    return _make_user


@pytest.fixture()
def upload_test_png(client: TestClient):
    created_files: list[Path] = []

    def _upload(token: str, site_id: int | None = None) -> dict:
        buf = io.BytesIO()
        Image.new("RGB", (4, 4), color=(79, 70, 229)).save(buf, format="PNG")
        buf.seek(0)
        qs = f"?site_id={site_id}" if site_id is not None else ""
        res = client.post(
            f"/api/media/upload{qs}",
            headers={"Authorization": f"Bearer {token}"},
            files={"file": ("pytest_sample.png", buf, "image/png")},
        )
        assert res.status_code == 201, res.text
        payload = res.json()
        created_files.append(UPLOAD_DIR / payload["stored_filename"])
        return payload

    yield _upload

    for path in created_files:
        if path.exists():
            path.unlink()
