"""API route tests for SmartScrape."""

import asyncio
import pytest
import pytest_asyncio
from unittest.mock import patch, AsyncMock, MagicMock

# Mock heavy ML imports before importing app modules
import sys
sys.modules["transformers"] = MagicMock()
sys.modules["sentence_transformers"] = MagicMock()
sys.modules["torch"] = MagicMock()

from httpx import AsyncClient, ASGITransport
from app.main import app
from app.core.database import init_db, get_db


@pytest_asyncio.fixture
async def client():
    """Create test client with fresh database."""
    await init_db()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.mark.asyncio
async def test_health(client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "healthy"


@pytest.mark.asyncio
async def test_register_and_login(client):
    # Register
    resp = await client.post("/api/v1/auth/register", json={
        "email": "test@example.com",
        "username": "testuser",
        "password": "password123",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data

    # Login
    resp = await client.post("/api/v1/auth/login", json={
        "email": "test@example.com",
        "password": "password123",
    })
    assert resp.status_code == 200
    assert "access_token" in resp.json()


@pytest.mark.asyncio
async def test_register_duplicate(client):
    await client.post("/api/v1/auth/register", json={
        "email": "dup@test.com",
        "username": "dup",
        "password": "password123",
    })
    resp = await client.post("/api/v1/auth/register", json={
        "email": "dup@test.com",
        "username": "dup2",
        "password": "password123",
    })
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_me_unauthorized(client):
    resp = await client.get("/api/v1/auth/me")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_me_authorized(client):
    reg = await client.post("/api/v1/auth/register", json={
        "email": "me@test.com",
        "username": "meuser",
        "password": "pass123",
    })
    token = reg.json()["access_token"]

    resp = await client.get("/api/v1/auth/me", headers={
        "Authorization": f"Bearer {token}",
    })
    assert resp.status_code == 200
    assert resp.json()["email"] == "me@test.com"


@pytest.mark.asyncio
async def test_scrape_invalid_url(client):
    resp = await client.post("/api/v1/scrape", json={
        "url": "not-a-url",
        "job_type": "single",
    })
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_get_job_not_found(client):
    resp = await client.get("/api/v1/jobs/nonexistent")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_list_jobs_empty(client):
    resp = await client.get("/api/v1/jobs")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 0
    assert data["jobs"] == []


@pytest.mark.asyncio
@patch("app.api.routes.run_pipeline", new_callable=AsyncMock)
@patch("app.api.routes.create_job", new_callable=AsyncMock, return_value="test-job-id")
async def test_start_scrape(mock_create, mock_pipeline, client):
    # Insert a mock job row
    db = await get_db()
    await db.execute(
        """INSERT INTO scrape_jobs (id, url, job_type, status, config, progress, pages_scraped)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        ("test-job-id", "https://example.com", "single", "pending", "{}", 0.0, 0),
    )
    await db.commit()
    await db.close()

    resp = await client.post("/api/v1/scrape", json={
        "url": "https://example.com",
        "job_type": "single",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == "test-job-id"
    assert data["status"] == "pending"


@pytest.mark.asyncio
async def test_search_no_pages(client):
    resp = await client.post("/api/v1/search", json={
        "job_id": "nonexistent",
        "query": "test",
    })
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_diff_missing_jobs(client):
    resp = await client.get("/api/v1/diff/job1/job2")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_export_missing_job(client):
    resp = await client.post("/api/v1/export", json={
        "job_id": "nonexistent",
        "format": "json",
    })
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_schedules_require_auth(client):
    resp = await client.get("/api/v1/schedules")
    assert resp.status_code == 401

    resp = await client.post("/api/v1/schedules", json={
        "url": "https://example.com",
        "cron_expression": "0 */6 * * *",
    })
    assert resp.status_code == 401
