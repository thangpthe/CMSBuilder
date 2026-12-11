"""Browser UI E2E test suite for CMSBuilder Phase 3 (12 mandatory flows).

Runs against an independent test PostgreSQL database (never Neon) with an
isolated FastAPI backend + Vite preview server, using Playwright.
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from uuid import uuid4

from playwright.sync_api import sync_playwright
from sqlalchemy import create_engine, text

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "backend"
FRONTEND_DIR = ROOT_DIR / "frontend"

DEFAULT_TEST_DB_URL = (
    "postgresql+psycopg://postgres:restoretest@127.0.0.1:5439/cmsbuilder_test"
)


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _wait_for_http(url: str, timeout_s: float = 30.0) -> None:
    deadline = time.time() + timeout_s
    last_err: Exception | None = None
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                if resp.status < 500:
                    return
        except Exception as exc:  # noqa: BLE001
            last_err = exc
        time.sleep(0.4)
    raise RuntimeError(f"Timed out waiting for {url}: {last_err}")


def _verify_test_db(db_url: str) -> None:
    if "neon.tech" in db_url.lower():
        raise RuntimeError("Refusing to run E2E against Neon production database.")
    engine = create_engine(db_url, pool_pre_ping=True)
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    engine.dispose()


def _register_user(api_base: str, username: str, password: str) -> None:
    import json

    req = urllib.request.Request(
        f"{api_base}/api/auth/register",
        data=json.dumps({"username": username, "password": password}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=5) as resp:
        if resp.status != 201:
            raise RuntimeError(f"Register failed: {resp.status}")


def run_e2e() -> None:
    db_url = os.getenv("TEST_DATABASE_URL", DEFAULT_TEST_DB_URL)
    _verify_test_db(db_url)

    backend_port = _find_free_port()
    frontend_port = _find_free_port()
    api_base = f"http://127.0.0.1:{backend_port}"
    ui_base = f"http://127.0.0.1:{frontend_port}"

    backend_env = os.environ.copy()
    backend_env["DATABASE_URL"] = db_url
    backend_env["CORS_ORIGINS"] = ui_base

    backend_proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(backend_port),
        ],
        cwd=str(BACKEND_DIR),
        env=backend_env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )

    frontend_env = os.environ.copy()
    frontend_env["VITE_API_URL"] = api_base
    frontend_proc = subprocess.Popen(
        [
            "npx",
            "vite",
            "--host",
            "127.0.0.1",
            "--port",
            str(frontend_port),
            "--strictPort",
        ],
        cwd=str(FRONTEND_DIR),
        env=frontend_env,
        shell=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )

    try:
        _wait_for_http(f"{api_base}/api/health", timeout_s=30)
        _wait_for_http(ui_base, timeout_s=30)

        run_id = uuid4().hex[:8]
        user_a = f"e2e_a_{run_id}"
        user_b = f"e2e_b_{run_id}"
        password = "Password123!"
        _register_user(api_base, user_a, password)
        _register_user(api_base, user_b, password)

        site1_name = f"Alpha Site {run_id}"
        site1_slug = f"alpha-{run_id}"
        site2_name = f"Beta Site {run_id}"
        site2_slug = f"beta-{run_id}"
        shared_page_slug = "about-us"

        with sync_playwright() as p:
            try:
                browser = p.chromium.launch(channel="msedge", headless=True)
            except Exception:
                browser = p.chromium.launch(headless=True)

            context = browser.new_context(viewport={"width": 1366, "height": 900})
            page = context.new_page()

            # 1. Đăng nhập User A
            page.goto(f"{ui_base}/login", wait_until="networkidle")
            page.fill('input[name="identifier"], input[type="text"]', user_a)
            page.fill('input[name="password"], input[type="password"]', password)
            page.click('button[type="submit"]')
            page.wait_for_url("**/pages**", timeout=15000)
            print("[PASS] Flow 1: Login")

            # 2. Tạo hai Sites
            page.goto(f"{ui_base}/sites", wait_until="networkidle")
            for s_name, s_slug in [(site1_name, site1_slug), (site2_name, site2_slug)]:
                page.click('[data-testid="create-site-btn"]')
                dialog = page.locator('[role="dialog"]')
                inputs = dialog.locator("input")
                inputs.nth(0).fill(s_name)
                inputs.nth(1).fill(s_slug)
                dialog.locator('button[type="submit"]').click()
                page.locator(f'[data-testid="site-card-{s_slug}"]').wait_for(timeout=10000)
            print("[PASS] Flow 2: Create two Sites")

            # 3. Chuyển đổi giữa hai Sites & 4. Tạo hai Pages trùng slug trên hai Sites & 5. Publish
            page.goto(f"{ui_base}/pages", wait_until="networkidle")
            switcher = page.locator('[data-testid="site-switcher"]')
            switcher.wait_for(timeout=10000)

            # Site 1 -> Create & Publish page
            site1_opt = switcher.locator("option", has_text=site1_name).get_attribute("value")
            switcher.select_option(site1_opt)
            page.locator('[data-testid="active-site-banner"]', has_text=site1_slug).wait_for()

            page.click('button:has-text("Tạo trang mới")')
            modal = page.locator('[data-testid="page-form-modal"]')
            modal.locator("input").nth(0).fill("Alpha About Us")
            modal.locator("input").nth(1).fill(shared_page_slug)
            modal.locator("textarea").fill("Alpha site description v1")
            modal.locator('input[value="published"]').check()
            modal.locator('button[type="submit"]').click()
            page.locator('[data-testid="page-row"]', has_text="Alpha About Us").wait_for()

            # Switch to Site 2 -> Create & Publish page with same slug
            site2_opt = switcher.locator("option", has_text=site2_name).get_attribute("value")
            switcher.select_option(site2_opt)
            page.locator('[data-testid="active-site-banner"]', has_text=site2_slug).wait_for()

            page.click('button:has-text("Tạo trang mới")')
            modal = page.locator('[data-testid="page-form-modal"]')
            modal.locator("input").nth(0).fill("Beta About Us")
            modal.locator("input").nth(1).fill(shared_page_slug)
            modal.locator("textarea").fill("Beta site description v1")
            modal.locator('input[value="published"]').check()
            modal.locator('button[type="submit"]').click()
            page.locator('[data-testid="page-row"]', has_text="Beta About Us").wait_for()
            print("[PASS] Flows 3, 4, 5: Switch Sites, Create duplicate-slug Pages, Publish")

            # 6. Mở URL công khai từng Site và xác minh nội dung đúng
            page.goto(f"{ui_base}/s/{site1_slug}/{shared_page_slug}", wait_until="networkidle")
            page.locator("text=Alpha About Us").first.wait_for(timeout=10000)
            page.goto(f"{ui_base}/s/{site2_slug}/{shared_page_slug}", wait_until="networkidle")
            page.locator("text=Beta About Us").first.wait_for(timeout=10000)
            print("[PASS] Flow 6: Public Site-scoped URLs")

            # 7. Sửa Page để tạo phiên bản mới
            page.goto(f"{ui_base}/pages", wait_until="networkidle")
            switcher.select_option(site1_opt)
            row = page.locator('[data-testid="page-row"]', has_text="Alpha About Us")
            row.wait_for()
            row.locator('button[title="Chỉnh sửa"]').click()
            modal = page.locator('[data-testid="page-form-modal"]')
            modal.locator("input").nth(0).fill("Alpha About Us V2")
            modal.locator('button[type="submit"]').click()
            page.locator('[data-testid="page-row"]', has_text="Alpha About Us V2").wait_for()
            print("[PASS] Flow 7: Edit Page to create new version")

            # 8. Mở lịch sử phiên bản & 9. Restore phiên bản cũ & 10. Kiểm tra Page sau Restore
            row_v2 = page.locator('[data-testid="page-row"]', has_text="Alpha About Us V2")
            row_v2.locator('button[title="Lịch sử phiên bản"]').click()
            ver_modal = page.locator('[data-testid="page-version-modal"]')
            ver_modal.wait_for()
            ver_modal.locator('[data-testid="version-item-1"]').click()
            ver_modal.locator('[data-testid="restore-version-btn"]').click()
            ver_modal.locator('[data-testid="confirm-restore-version-btn"]').click()
            ver_modal.locator('[data-testid="version-item-3"]').wait_for(timeout=10000)
            ver_modal.locator('button[aria-label="Đóng lịch sử phiên bản"]').click()
            page.locator('[data-testid="page-row"]', has_text="Alpha About Us").wait_for()
            print("[PASS] Flows 8, 9, 10: Version history, Restore, and Post-restore check")

            # 12. Kiểm tra Site suspended không hiển thị công khai
            page.goto(f"{ui_base}/sites", wait_until="networkidle")
            site1_card = page.locator(f'[data-testid="site-card-{site1_slug}"]')
            site1_card.locator('button[title="Chỉnh sửa Website"]').click()
            edit_dialog = page.locator('[role="dialog"]')
            edit_dialog.locator("select").select_option("suspended")
            edit_dialog.locator('button[type="submit"]').click()
            site1_card.locator("text=suspended").wait_for()

            page.goto(f"{ui_base}/s/{site1_slug}/{shared_page_slug}", wait_until="networkidle")
            if page.locator("text=Alpha About Us").count() > 0:
                raise AssertionError("Suspended site page must not be publicly visible")
            print("[PASS] Flow 12: Suspended Site is hidden from public")

            # 11. Kiểm tra User khác không thể truy cập Site
            context_b = browser.new_context(viewport={"width": 1366, "height": 900})
            page_b = context_b.new_page()
            page_b.goto(f"{ui_base}/login", wait_until="networkidle")
            page_b.fill('input[name="identifier"], input[type="text"]', user_b)
            page_b.fill('input[name="password"], input[type="password"]', password)
            page_b.click('button[type="submit"]')
            page_b.wait_for_url("**/pages**", timeout=15000)
            page_b.goto(f"{ui_base}/sites", wait_until="networkidle")
            if page_b.locator(f'[data-testid="site-card-{site1_slug}"]').count() > 0:
                raise AssertionError("User B must not see User A's sites")
            print("[PASS] Flow 11: Cross-user Site isolation")

            context_b.close()
            context.close()
            browser.close()
    finally:
        backend_proc.terminate()
        frontend_proc.terminate()
        backend_proc.wait(timeout=5)
        frontend_proc.wait(timeout=5)


if __name__ == "__main__":
    run_e2e()
