"""API routes for SmartScrape."""

import asyncio
import json
import logging
import os
import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse

from app.core.auth import (
    authenticate_user,
    get_current_user,
    register_user,
    require_user,
)
from app.core.cache import cache_get, cache_set, cache_delete
from app.core.config import settings
from app.core.database import get_db
from app.models.schemas import (
    BatchScrapeRequest,
    BatchScrapeResponse,
    DiffResult,
    ExportRequest,
    JobsListResponse,
    ScheduleCreate,
    ScheduleResponse,
    ScrapeJobStatus,
    ScrapeRequest,
    ScrapeResult,
    SearchRequest,
    SearchResponse,
    TokenResponse,
    UserLogin,
    UserProfile,
    UserRegister,
)
from app.services.pipeline import create_job, run_pipeline
from app.services.progress import progress_manager
from app.utils.validators import validate_url, validate_cron

logger = logging.getLogger(__name__)

# Routers
auth_router = APIRouter(prefix="/api/v1/auth", tags=["auth"])
router = APIRouter(prefix="/api/v1", tags=["scrape"])
health_router = APIRouter(tags=["health"])


# --- Auth ---

@auth_router.post("/register", response_model=TokenResponse)
async def api_register(data: UserRegister):
    """Register a new user."""
    return await register_user(data.email, data.username, data.password)


@auth_router.post("/login", response_model=TokenResponse)
async def api_login(data: UserLogin):
    """Login and get JWT token."""
    return await authenticate_user(data.email, data.password)


@auth_router.get("/me", response_model=UserProfile)
async def api_me(user: dict = Depends(require_user)):
    """Get current user profile."""
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT id, username, email FROM users WHERE id = ?", (user["id"],)
        )
        row = await cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="User not found")
        return {"id": row["id"], "username": row["username"], "email": row["email"]}
    finally:
        await db.close()


# --- Scrape Jobs ---

@router.post("/scrape", response_model=ScrapeJobStatus)
async def api_start_scrape(
    request: ScrapeRequest,
    user: Optional[dict] = Depends(get_current_user),
):
    """Start a new scrape job."""
    if not validate_url(request.url):
        raise HTTPException(status_code=400, detail="Invalid URL")

    config = request.model_dump()
    user_id = user["id"] if user else None

    job_id = await create_job(
        url=request.url,
        job_type=request.job_type,
        config=config,
        user_id=user_id,
    )

    # Run pipeline in background
    asyncio.create_task(run_pipeline(job_id, config))

    db = await get_db()
    try:
        cursor = await db.execute("SELECT * FROM scrape_jobs WHERE id = ?", (job_id,))
        row = await cursor.fetchone()
        return _row_to_job_status(row)
    finally:
        await db.close()


@router.get("/jobs", response_model=JobsListResponse)
async def api_list_jobs(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    status: Optional[str] = None,
    user: Optional[dict] = Depends(get_current_user),
):
    """List scrape jobs."""
    db = await get_db()
    try:
        offset = (page - 1) * per_page
        conditions = []
        params = []

        if user:
            conditions.append("user_id = ?")
            params.append(user["id"])
        if status:
            conditions.append("status = ?")
            params.append(status)

        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        # Count
        cursor = await db.execute(f"SELECT COUNT(*) FROM scrape_jobs {where}", params)
        total = (await cursor.fetchone())[0]

        # Fetch
        cursor = await db.execute(
            f"SELECT * FROM scrape_jobs {where} ORDER BY created_at DESC LIMIT ? OFFSET ?",
            params + [per_page, offset],
        )
        rows = await cursor.fetchall()

        jobs = [_row_to_job_status(r) for r in rows]
        return {"jobs": jobs, "total": total, "page": page, "per_page": per_page}
    finally:
        await db.close()


@router.get("/jobs/{job_id}", response_model=ScrapeJobStatus)
async def api_get_job(job_id: str):
    """Get job status."""
    # Check cache first
    cached = await cache_get(f"job:{job_id}")
    if cached:
        return cached

    db = await get_db()
    try:
        cursor = await db.execute("SELECT * FROM scrape_jobs WHERE id = ?", (job_id,))
        row = await cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Job not found")

        result = _row_to_job_status(row)

        # Cache completed jobs
        if result["status"] == "completed":
            await cache_set(f"job:{job_id}", result, ttl=3600)

        return result
    finally:
        await db.close()


@router.get("/jobs/{job_id}/result", response_model=ScrapeResult)
async def api_get_result(job_id: str):
    """Get full scrape result."""
    # Check cache
    cached = await cache_get(f"result:{job_id}")
    if cached:
        return cached

    db = await get_db()
    try:
        # Job
        cursor = await db.execute("SELECT * FROM scrape_jobs WHERE id = ?", (job_id,))
        job_row = await cursor.fetchone()
        if not job_row:
            raise HTTPException(status_code=404, detail="Job not found")
        if job_row["status"] != "completed":
            raise HTTPException(status_code=400, detail="Job not yet completed")

        job = _row_to_job_status(job_row)

        # Pages
        cursor = await db.execute(
            "SELECT url, title, word_count, status_code FROM scraped_pages WHERE job_id = ?",
            (job_id,),
        )
        page_rows = await cursor.fetchall()
        pages = [
            {
                "url": r["url"],
                "title": r["title"],
                "word_count": r["word_count"],
                "status_code": r["status_code"],
            }
            for r in page_rows
        ]

        # Extracted data
        cursor = await db.execute(
            "SELECT * FROM extracted_data WHERE job_id = ?", (job_id,)
        )
        ext_rows = await cursor.fetchall()
        extracted = {}
        for r in ext_rows:
            url = r["page_url"]
            if url not in extracted:
                extracted[url] = []
            extracted[url].append({
                "field_name": r["field_name"],
                "field_value": r["field_value"],
                "selector": r["selector"],
                "extraction_method": r["extraction_method"],
                "confidence": r["confidence"],
            })

        # Analysis
        cursor = await db.execute(
            "SELECT * FROM analysis_results WHERE job_id = ?", (job_id,)
        )
        analysis_rows = await cursor.fetchall()
        analysis = [
            {
                "analysis_type": r["analysis_type"],
                "data": json.loads(r["result_data"]) if r["result_data"] else {},
            }
            for r in analysis_rows
        ]

        result = {
            "job": job,
            "pages": pages,
            "extracted_data": extracted,
            "analysis": analysis,
        }

        await cache_set(f"result:{job_id}", result, ttl=3600)
        return result
    finally:
        await db.close()


@router.delete("/jobs/{job_id}")
async def api_delete_job(
    job_id: str,
    user: dict = Depends(require_user),
):
    """Delete a scrape job and all its data."""
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT user_id FROM scrape_jobs WHERE id = ?", (job_id,)
        )
        row = await cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Job not found")
        if row["user_id"] and row["user_id"] != user["id"]:
            raise HTTPException(status_code=403, detail="Not authorized")

        await db.execute("DELETE FROM extracted_data WHERE job_id = ?", (job_id,))
        await db.execute("DELETE FROM scraped_pages WHERE job_id = ?", (job_id,))
        await db.execute("DELETE FROM analysis_results WHERE job_id = ?", (job_id,))
        await db.execute("DELETE FROM scrape_jobs WHERE id = ?", (job_id,))
        await db.commit()

        await cache_delete(f"job:{job_id}")
        await cache_delete(f"result:{job_id}")

        return {"message": "Job deleted"}
    finally:
        await db.close()


# --- Batch ---

@router.post("/batch", response_model=BatchScrapeResponse)
async def api_batch_scrape(
    request: BatchScrapeRequest,
    user: Optional[dict] = Depends(get_current_user),
):
    """Start batch scrape jobs for multiple URLs."""
    batch_id = str(uuid.uuid4())[:8]
    job_ids = []
    user_id = user["id"] if user else None

    for url in request.urls:
        if not validate_url(url):
            continue

        config = {
            "url": url,
            "job_type": "single",
            "enable_js": request.enable_js,
            "enable_analysis": request.enable_analysis,
            "extraction": request.extraction.model_dump() if request.extraction else {},
        }

        jid = await create_job(url=url, config=config, user_id=user_id)
        job_ids.append(jid)
        asyncio.create_task(run_pipeline(jid, config))

    return {"batch_id": batch_id, "job_ids": job_ids, "total": len(job_ids)}


# --- Search ---

@router.post("/search", response_model=SearchResponse)
async def api_search(request: SearchRequest):
    """Semantic search across scraped pages."""
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT url, content_text FROM scraped_pages WHERE job_id = ?",
            (request.job_id,),
        )
        rows = await cursor.fetchall()
        if not rows:
            raise HTTPException(status_code=404, detail="No pages found for job")

        pages = [{"url": r["url"], "text": r["content_text"] or ""} for r in rows]

        from app.services.trends import semantic_search

        results = await asyncio.to_thread(
            semantic_search, request.query, pages, request.top_k
        )

        return {"query": request.query, "results": results}
    finally:
        await db.close()


# --- Diff ---

@router.get("/diff/{job_id_a}/{job_id_b}")
async def api_diff(job_id_a: str, job_id_b: str):
    """Compare content between two scrape jobs of the same URL."""
    db = await get_db()
    try:
        cursor_a = await db.execute(
            "SELECT content_text, content_html FROM scraped_pages WHERE job_id = ? LIMIT 1",
            (job_id_a,),
        )
        row_a = await cursor_a.fetchone()

        cursor_b = await db.execute(
            "SELECT content_text, content_html FROM scraped_pages WHERE job_id = ? LIMIT 1",
            (job_id_b,),
        )
        row_b = await cursor_b.fetchone()

        if not row_a or not row_b:
            raise HTTPException(status_code=404, detail="One or both jobs not found")

        from app.services.diff import compute_diff, compute_structural_diff

        text_diff = await asyncio.to_thread(
            compute_diff, row_a["content_text"] or "", row_b["content_text"] or ""
        )
        struct_diff = await asyncio.to_thread(
            compute_structural_diff, row_a["content_html"] or "", row_b["content_html"] or ""
        )

        return {**text_diff, **struct_diff}
    finally:
        await db.close()


# --- Export ---

@router.post("/export")
async def api_export(request: ExportRequest):
    """Export scrape results in various formats."""
    db = await get_db()
    try:
        # Get job data
        cursor = await db.execute("SELECT * FROM scrape_jobs WHERE id = ?", (request.job_id,))
        job_row = await cursor.fetchone()
        if not job_row:
            raise HTTPException(status_code=404, detail="Job not found")

        job = _row_to_job_status(job_row)

        # Get pages
        cursor = await db.execute(
            "SELECT url, title, word_count, status_code FROM scraped_pages WHERE job_id = ?",
            (request.job_id,),
        )
        pages = [dict(r) for r in await cursor.fetchall()]

        # Get extracted data
        cursor = await db.execute(
            "SELECT * FROM extracted_data WHERE job_id = ?", (request.job_id,)
        )
        ext_rows = await cursor.fetchall()
        extracted = {}
        for r in ext_rows:
            url = r["page_url"]
            if url not in extracted:
                extracted[url] = []
            extracted[url].append(dict(r))

        # Get analysis
        analysis = []
        if request.include_analysis:
            cursor = await db.execute(
                "SELECT * FROM analysis_results WHERE job_id = ?", (request.job_id,)
            )
            for r in await cursor.fetchall():
                analysis.append({
                    "analysis_type": r["analysis_type"],
                    "result_data": json.loads(r["result_data"]) if r["result_data"] else {},
                })

        from app.services.export import (
            export_json, export_csv, export_markdown, export_excel, export_pdf, save_export
        )

        os.makedirs(settings.export_dir, exist_ok=True)

        if request.format == "json":
            content = export_json({
                "job": job, "pages": pages, "extracted_data": extracted, "analysis": analysis
            })
            filepath = await save_export(request.job_id, "json", content)
        elif request.format == "csv":
            content = export_csv(extracted, pages)
            filepath = await save_export(request.job_id, "csv", content)
        elif request.format == "markdown":
            content = export_markdown(job, pages, extracted, analysis)
            filepath = await save_export(request.job_id, "markdown", content)
        elif request.format == "excel":
            filepath = os.path.join(settings.export_dir, f"{request.job_id}.xlsx")
            await asyncio.to_thread(export_excel, extracted, pages, analysis, filepath)
        elif request.format == "pdf":
            filepath = os.path.join(settings.export_dir, f"{request.job_id}.pdf")
            await asyncio.to_thread(export_pdf, job, pages, extracted, analysis, filepath)
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported format: {request.format}")

        return FileResponse(
            filepath,
            filename=f"smartscrape_{request.job_id}.{request.format}",
            media_type="application/octet-stream",
        )
    finally:
        await db.close()


# --- Schedules ---

@router.post("/schedules", response_model=ScheduleResponse)
async def api_create_schedule(
    request: ScheduleCreate,
    user: dict = Depends(require_user),
):
    """Create a scheduled recurring scrape."""
    if not validate_url(request.url):
        raise HTTPException(status_code=400, detail="Invalid URL")
    if not validate_cron(request.cron_expression):
        raise HTTPException(status_code=400, detail="Invalid cron expression")

    db = await get_db()
    try:
        cursor = await db.execute(
            """INSERT INTO schedules (user_id, url, cron_expression, config)
               VALUES (?, ?, ?, ?)""",
            (user["id"], request.url, request.cron_expression,
             json.dumps(request.config) if request.config else None),
        )
        await db.commit()
        schedule_id = cursor.lastrowid

        cursor = await db.execute("SELECT * FROM schedules WHERE id = ?", (schedule_id,))
        row = await cursor.fetchone()
        return _row_to_schedule(row)
    finally:
        await db.close()


@router.get("/schedules")
async def api_list_schedules(user: dict = Depends(require_user)):
    """List user's scheduled scrapes."""
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT * FROM schedules WHERE user_id = ? ORDER BY created_at DESC",
            (user["id"],),
        )
        rows = await cursor.fetchall()
        return [_row_to_schedule(r) for r in rows]
    finally:
        await db.close()


@router.delete("/schedules/{schedule_id}")
async def api_delete_schedule(
    schedule_id: int,
    user: dict = Depends(require_user),
):
    """Delete a schedule."""
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT user_id FROM schedules WHERE id = ?", (schedule_id,)
        )
        row = await cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Schedule not found")
        if row["user_id"] != user["id"]:
            raise HTTPException(status_code=403, detail="Not authorized")

        await db.execute("DELETE FROM schedules WHERE id = ?", (schedule_id,))
        await db.commit()
        return {"message": "Schedule deleted"}
    finally:
        await db.close()


# --- Page Content ---

@router.get("/jobs/{job_id}/pages/{page_index}/content")
async def api_get_page_content(job_id: str, page_index: int = 0):
    """Get full text content of a specific scraped page."""
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT url, title, content_text FROM scraped_pages WHERE job_id = ? LIMIT 1 OFFSET ?",
            (job_id, page_index),
        )
        row = await cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Page not found")

        return {
            "url": row["url"],
            "title": row["title"],
            "content": row["content_text"],
        }
    finally:
        await db.close()


# --- Re-analyze ---

@router.post("/jobs/{job_id}/reanalyze")
async def api_reanalyze(
    job_id: str,
    custom_prompt: Optional[str] = None,
):
    """Re-run analysis on existing scraped data."""
    db = await get_db()
    try:
        cursor = await db.execute("SELECT status FROM scrape_jobs WHERE id = ?", (job_id,))
        row = await cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Job not found")
        if row["status"] != "completed":
            raise HTTPException(status_code=400, detail="Job not completed")

        # Get existing pages
        cursor = await db.execute(
            "SELECT url, content_text, title FROM scraped_pages WHERE job_id = ?",
            (job_id,),
        )
        page_rows = await cursor.fetchall()
        pages = [
            {"url": r["url"], "text": r["content_text"] or "", "title": r["title"]}
            for r in page_rows
        ]

        # Delete old analysis
        await db.execute("DELETE FROM analysis_results WHERE job_id = ?", (job_id,))
        await db.commit()
    finally:
        await db.close()

    # Re-run analysis
    from app.services.summarizer import summarize_text
    from app.services.ner import extract_entities_batch
    from app.services.trends import detect_trends
    from app.services.pipeline import _store_analysis

    all_text = "\n\n".join(p["text"] for p in pages)

    try:
        summary = await asyncio.to_thread(
            summarize_text, all_text, custom_prompt=custom_prompt
        )
        await _store_analysis(job_id, "summary", summary)
    except Exception as e:
        logger.warning("Re-summarization failed: %s", e)

    try:
        entities = await asyncio.to_thread(
            extract_entities_batch, [p["text"] for p in pages]
        )
        await _store_analysis(job_id, "ner", entities)
    except Exception as e:
        logger.warning("Re-NER failed: %s", e)

    if len(pages) > 1:
        try:
            trends = await asyncio.to_thread(detect_trends, pages)
            await _store_analysis(job_id, "trends", trends)
        except Exception as e:
            logger.warning("Re-trend detection failed: %s", e)

    await cache_delete(f"result:{job_id}")

    return {"message": "Re-analysis complete", "job_id": job_id}


# --- WebSocket ---

@router.websocket("/ws/{job_id}")
async def websocket_progress(websocket: WebSocket, job_id: str):
    """WebSocket endpoint for real-time progress updates."""
    await progress_manager.connect(job_id, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        await progress_manager.disconnect(job_id, websocket)


# --- Health ---

@health_router.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "app": settings.app_name,
        "version": settings.app_version,
    }


# --- Helpers ---

def _row_to_job_status(row) -> dict:
    """Convert database row to ScrapeJobStatus dict."""
    return {
        "id": row["id"],
        "url": row["url"],
        "job_type": row["job_type"],
        "status": row["status"],
        "progress": row["progress"] or 0.0,
        "current_step": row["current_step"],
        "pages_scraped": row["pages_scraped"] or 0,
        "error": row["error"],
        "created_at": row["created_at"],
        "completed_at": row["completed_at"],
    }


def _row_to_schedule(row) -> dict:
    """Convert database row to ScheduleResponse dict."""
    return {
        "id": row["id"],
        "url": row["url"],
        "cron_expression": row["cron_expression"],
        "enabled": bool(row["enabled"]),
        "last_run": row["last_run"],
        "next_run": row["next_run"],
        "created_at": row["created_at"],
    }
