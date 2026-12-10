"""Shared pytest fixtures.

Environment overrides happen *before* application modules are imported, so the
test run uses a throwaway data directory and never touches your real brain.
The session client is signed in as the first user (admin) of a fresh install.
Set SECONDME_TEST_DATABASE_URL to run the whole suite against Postgres.
"""

import os
import shutil
import sys
import tempfile
from pathlib import Path

# Make the src/ layout importable when tests run without an installed package.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

TEST_HOME = Path(tempfile.mkdtemp(prefix="secondme-test-"))
os.environ["SECONDME_HOME"] = str(TEST_HOME)
os.environ["DATABASE_URL"] = os.environ.get("SECONDME_TEST_DATABASE_URL") or f"sqlite:///{(TEST_HOME / 'test.db').as_posix()}"
os.environ["ENABLE_TRACING"] = "false"
os.environ["PROJECTS_DIR"] = str(TEST_HOME / "projects")  # teams' default folders, never in your user folder
os.environ["LOCATION_REFRESH_MINUTES"] = "0"  # no background location lookups (PowerShell / IP services) in tests
os.environ["SECRET_KEY"] = "test-secret-key-0123456789-abcdefghijklmnop"
for _var in ("SECONDME_SERVER", "SECONDME_TOKEN", "SECONDME_WORKSPACE"):
    os.environ.pop(_var, None)

import pytest
from fastapi.testclient import TestClient

from secondme.api.app import create_app
from secondme.application.common.interfaces import PageInfo
from secondme.application.common.scope import Scope
from secondme.infrastructure.database.session import engine

API = "/api/v1"
ADMIN = {"email": "admin@example.com", "password": "admin-pass-123", "name": "Admin"}


class FakeFetcher:
    """Stands in for the web: every URL is a page about a Python PDF library."""

    async def fetch(self, url: str) -> PageInfo:
        return PageInfo(url=url, title="PdfMagic — parse PDF with Python",
                        description="A Python library to extract text and tables from PDF files.",
                        text="pip install pdfmagic. Extract tables from pdf documents for RAG pipelines.")


@pytest.fixture(scope="session")
def client():
    """Signed in as the admin; every request carries its session token."""
    try:
        with TestClient(create_app()) as test_client:
            container = test_client.app.state.container
            container.knowledge._fetcher = FakeFetcher()
            container.runtime._fetcher = FakeFetcher()
            response = test_client.post(f"{API}/auth/register", json=ADMIN)
            assert response.status_code == 200, response.text
            test_client.headers["Authorization"] = f"Bearer {response.json()['data']['token']}"
            yield test_client
    finally:
        engine.dispose()
        if not os.environ.get("SECONDME_TEST_DATABASE_URL"):
            shutil.rmtree(TEST_HOME, ignore_errors=True)


@pytest.fixture(scope="session")
def admin_scope(client) -> Scope:
    """The admin's personal-workspace scope, for calling services directly."""
    me = client.get(f"{API}/auth/me").json()["data"]
    return Scope(user_id=me["user"]["id"], workspace_id=me["workspace"]["id"], role="owner", is_admin=True)


def data(response):
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["success"] is True
    return body["data"]


def login_headers(client, email: str, password: str, workspace: str | None = None) -> dict:
    token = data(client.post(f"{API}/auth/login", json={"email": email, "password": password}, headers={"Authorization": ""}))["token"]
    headers = {"Authorization": f"Bearer {token}"}
    if workspace:
        headers["X-Workspace"] = workspace
    return headers
