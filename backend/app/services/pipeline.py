"""Scrape pipeline orchestrator — coordinates fetching, parsing, extraction, and analysis."""

import asyncio
import json
import logging
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.core.config import settings
from app.core.database import get_db
from app.services.progress import progress_manager

logger = logging.getLogger(__name__)

# Concurrency limiter
_semaphore = asyncio.Semaphore(settings.max_concurrent_scrapes)


async def create_job(
    url: str,
    job_type: str = "single",
    config: Optional[Dict[str, Any]] = None,
    user_id: Optional[int] = None,
) -> str:
    """Create a new scrape job in the database."""
    job_id = str(uuid.uuid4())[:12]

    db = await get_db()
    try:
        await db.execute(
            """INSERT INTO scrape_jobs (id, user_id, url, job_type, status, config)
               VALUES (?, ?, ?, ?, 'pending', ?)""",
            (job_id, user_id, url, job_type, json.dumps(config) if config else None),
        )
        await db.commit()
    finally:
        await db.close()

    return job_id


async def run_pipeline(job_id: str, config: Dict[str, Any]):
    """
    Run the complete scrape pipeline.

    Steps:
    1. Validate URL and check robots.txt
    2. Fetch page(s)
    3. Parse HTML and extract content
    4. Apply CSS selector extraction
    5. Apply LLM extraction (if configured)
    6. Extract metadata, links, images, tables
    7. Run summarization
    8. Run NER
    9. Run trend detection (multi-page)
    10. Store results
    11. Finalize
    """
    async with _semaphore:
        try:
            await _update_job(job_id, status="processing", progress=0, current_step="Initializing")
            await progress_manager.send_progress(job_id, "processing", 0, "Initializing")

            url = config.get("url", "")
            job_type = config.get("job_type", "single")
            enable_js = config.get("enable_js", False)
            enable_analysis = config.get("enable_analysis", True)
            extraction_config = config.get("extraction", {})
            crawl_config = config.get("crawl", {})
            custom_headers = config.get("custom_headers")
            proxy = config.get("proxy")
            timeout = config.get("timeout", 30)
            custom_prompt = config.get("custom_prompt")

            # Step 1: Validate and check robots.txt
            await _update_step(job_id, "Checking robots.txt", 5)
            from app.services.fetcher import check_robots_txt
            allowed = await asyncio.to_thread(lambda: True)  # robots check is async
            if not await check_robots_txt(url):
                raise PermissionError(f"URL blocked by robots.txt: {url}")

            # Step 2: Fetch pages
            await _update_step(job_id, "Fetching pages", 10)
            pages_data = await _fetch_pages(
                url, job_type, crawl_config, enable_js,
                custom_headers, proxy, timeout
            )

            # Step 3: Parse and extract text
            await _update_step(job_id, "Parsing content", 25)
            parsed_pages = await asyncio.to_thread(_parse_pages, pages_data)

            # Store pages
            await _store_pages(job_id, parsed_pages)
            await _update_job(job_id, pages_scraped=len(parsed_pages))

            # Step 4: CSS selector extraction
            extracted_data = {}
            if extraction_config.get("selectors"):
                await _update_step(job_id, "Extracting with selectors", 35)
                extracted_data = await asyncio.to_thread(
                    _extract_with_selectors, parsed_pages, extraction_config["selectors"]
                )

            # Step 5: LLM extraction
            if extraction_config.get("natural_language_query"):
                await _update_step(job_id, "AI-powered extraction", 42)
                try:
                    llm_data = await asyncio.to_thread(
                        _extract_with_llm, parsed_pages, extraction_config["natural_language_query"]
                    )
                    # Merge with existing
                    for url_key, fields in llm_data.items():
                        if url_key not in extracted_data:
                            extracted_data[url_key] = []
                        extracted_data[url_key].extend(fields)
                except Exception as e:
                    logger.warning("LLM extraction failed: %s", e)

            # Step 6: Additional extractions
            await _update_step(job_id, "Extracting metadata", 50)
            additional = await asyncio.to_thread(
                _extract_additional, parsed_pages, extraction_config
            )
            for url_key, fields in additional.items():
                if url_key not in extracted_data:
                    extracted_data[url_key] = []
                extracted_data[url_key].extend(fields)

            # Store extracted data
            await _store_extracted_data(job_id, extracted_data)

            # Analysis steps
            analysis_results = []

            if enable_analysis:
                # Step 7: Summarization
                await _update_step(job_id, "Summarizing content", 60)
                try:
                    summary = await asyncio.to_thread(
                        _summarize_pages, parsed_pages, custom_prompt
                    )
                    analysis_results.append({"type": "summary", "data": summary})
                    await _store_analysis(job_id, "summary", summary)
                except Exception as e:
                    logger.warning("Summarization failed: %s", e)

                # Step 8: NER
                await _update_step(job_id, "Extracting entities", 72)
                try:
                    entities = await asyncio.to_thread(_extract_entities, parsed_pages)
                    analysis_results.append({"type": "ner", "data": entities})
                    await _store_analysis(job_id, "ner", entities)
                except Exception as e:
                    logger.warning("NER failed: %s", e)

                # Step 9: Trend detection (only for multi-page)
                if len(parsed_pages) > 1:
                    await _update_step(job_id, "Detecting trends", 82)
                    try:
                        trends = await asyncio.to_thread(_detect_trends, parsed_pages)
                        analysis_results.append({"type": "trends", "data": trends})
                        await _store_analysis(job_id, "trends", trends)
                    except Exception as e:
                        logger.warning("Trend detection failed: %s", e)

            # Step 10: Content classification
            await _update_step(job_id, "Classifying content", 90)
            try:
                from app.services.llm_extractor import classify_content
                all_text = " ".join(p.get("text", "") for p in parsed_pages)
                classification = await asyncio.to_thread(classify_content, all_text[:3000])
                analysis_results.append({"type": "classification", "data": classification})
                await _store_analysis(job_id, "classification", classification)
            except Exception as e:
                logger.warning("Classification failed: %s", e)

            # Step 11: Finalize
            await _update_step(job_id, "Finalizing", 95)
            await _update_job(
                job_id,
                status="completed",
                progress=100,
                current_step="Done",
                completed_at=datetime.utcnow().isoformat(),
            )
            await progress_manager.send_progress(
                job_id, "completed", 100, "Done", pages_scraped=len(parsed_pages)
            )

            logger.info("Job %s completed: %d pages scraped", job_id, len(parsed_pages))

        except Exception as e:
            logger.error("Pipeline error for job %s: %s", job_id, e, exc_info=True)
            await _update_job(job_id, status="failed", error=str(e))
            await progress_manager.send_progress(
                job_id, "failed", 0, "Error", error=str(e)
            )


async def _fetch_pages(
    url: str,
    job_type: str,
    crawl_config: dict,
    enable_js: bool,
    custom_headers: Optional[dict],
    proxy: Optional[str],
    timeout: int,
) -> List[Dict[str, Any]]:
    """Fetch one or more pages."""
    from app.services.fetcher import fetch_page, fetch_page_js, discover_links, find_pagination_link

    pages = []

    if enable_js:
        html, status = await fetch_page_js(url, timeout * 1000)
        pages.append({"url": url, "html": html, "status_code": status})
    else:
        html, status, headers = await fetch_page(url, custom_headers, proxy, timeout)
        pages.append({"url": url, "html": html, "status_code": status, "headers": headers})

    if job_type == "crawl":
        max_pages = crawl_config.get("max_pages", 10)
        same_domain = crawl_config.get("same_domain_only", True)
        url_pattern = crawl_config.get("url_pattern")
        pagination_selector = crawl_config.get("pagination_selector")

        visited = {url}
        to_visit = []

        # Discover links from first page
        if pagination_selector:
            next_url = find_pagination_link(html, url, pagination_selector)
            if next_url and next_url not in visited:
                to_visit.append(next_url)
        else:
            links = discover_links(html, url, same_domain, url_pattern)
            to_visit.extend([l for l in links if l not in visited])

        # Crawl additional pages
        while to_visit and len(pages) < max_pages:
            next_url = to_visit.pop(0)
            if next_url in visited:
                continue
            visited.add(next_url)

            try:
                if enable_js:
                    page_html, page_status = await fetch_page_js(next_url, timeout * 1000)
                else:
                    page_html, page_status, _ = await fetch_page(
                        next_url, custom_headers, proxy, timeout
                    )
                pages.append({"url": next_url, "html": page_html, "status_code": page_status})

                # Discover more links
                if pagination_selector:
                    nxt = find_pagination_link(page_html, next_url, pagination_selector)
                    if nxt and nxt not in visited:
                        to_visit.append(nxt)
                elif len(pages) < max_pages:
                    new_links = discover_links(page_html, next_url, same_domain, url_pattern)
                    to_visit.extend([l for l in new_links if l not in visited])

            except Exception as e:
                logger.warning("Failed to fetch %s: %s", next_url, e)

    return pages


def _parse_pages(pages_data: List[Dict]) -> List[Dict]:
    """Parse HTML content for all pages."""
    from app.services.parser import extract_text, extract_title, extract_metadata

    parsed = []
    for page in pages_data:
        html = page.get("html", "")
        text = extract_text(html)
        title = extract_title(html)
        meta = extract_metadata(html)

        parsed.append({
            "url": page["url"],
            "html": html,
            "text": text,
            "title": title,
            "metadata": meta,
            "word_count": len(text.split()),
            "status_code": page.get("status_code", 200),
        })

    return parsed


def _extract_with_selectors(
    pages: List[Dict], selectors: List[Dict]
) -> Dict[str, List[Dict]]:
    """Apply CSS selectors across all pages."""
    from app.services.parser import extract_by_selectors

    results = {}
    for page in pages:
        extracted = extract_by_selectors(page["html"], selectors)
        fields = []
        for name, values in extracted.items():
            for val in values:
                fields.append({
                    "field_name": name,
                    "field_value": val,
                    "selector": next(
                        (s["selector"] for s in selectors if s["name"] == name), ""
                    ),
                    "extraction_method": "css",
                })
        if fields:
            results[page["url"]] = fields

    return results


def _extract_with_llm(
    pages: List[Dict], query: str
) -> Dict[str, List[Dict]]:
    """Apply LLM extraction across pages."""
    from app.services.llm_extractor import extract_with_llm, extract_with_patterns

    results = {}
    for page in pages:
        text = page.get("text", "")
        if not text:
            continue

        # Try LLM first, fallback to patterns
        try:
            extracted = extract_with_llm(text, query)
        except Exception:
            extracted = extract_with_patterns(text, query)

        fields = []
        for item in extracted:
            for key, value in item.items():
                fields.append({
                    "field_name": key,
                    "field_value": str(value),
                    "extraction_method": "llm",
                    "confidence": item.get("confidence"),
                })
        if fields:
            results[page["url"]] = fields

    return results


def _extract_additional(
    pages: List[Dict], config: dict
) -> Dict[str, List[Dict]]:
    """Extract links, images, tables, metadata."""
    from app.services.parser import extract_links, extract_images, extract_tables

    results = {}

    for page in pages:
        fields = []
        html = page.get("html", "")
        url = page.get("url", "")

        if config.get("extract_links"):
            links = extract_links(html, url)
            for link in links[:50]:
                fields.append({
                    "field_name": "link",
                    "field_value": f"{link['text']} → {link['url']}",
                    "extraction_method": "parser",
                })

        if config.get("extract_images"):
            images = extract_images(html, url)
            for img in images[:30]:
                fields.append({
                    "field_name": "image",
                    "field_value": f"{img['alt'] or 'No alt'} → {img['src']}",
                    "extraction_method": "parser",
                })

        if config.get("extract_tables"):
            tables = extract_tables(html)
            for i, table in enumerate(tables[:10]):
                fields.append({
                    "field_name": f"table_{i}",
                    "field_value": json.dumps(table),
                    "extraction_method": "parser",
                })

        if config.get("extract_metadata", True):
            meta = page.get("metadata", {})
            for key, value in meta.items():
                fields.append({
                    "field_name": f"meta_{key}",
                    "field_value": str(value)[:500],
                    "extraction_method": "metadata",
                })

        if fields:
            results[url] = fields

    return results


def _summarize_pages(pages: List[Dict], custom_prompt: Optional[str] = None) -> dict:
    """Summarize all pages."""
    from app.services.summarizer import summarize_text

    all_text = "\n\n".join(p.get("text", "") for p in pages)
    return summarize_text(all_text, custom_prompt=custom_prompt)


def _extract_entities(pages: List[Dict]) -> dict:
    """Run NER on all pages."""
    from app.services.ner import extract_entities_batch

    texts = [p.get("text", "") for p in pages]
    return extract_entities_batch(texts)


def _detect_trends(pages: List[Dict]) -> dict:
    """Run trend detection across pages."""
    from app.services.trends import detect_trends

    page_data = [
        {"url": p.get("url", ""), "text": p.get("text", ""), "title": p.get("title", "")}
        for p in pages
    ]
    return detect_trends(page_data)


# --- Database helpers ---

async def _update_job(job_id: str, **kwargs):
    """Update job in database."""
    db = await get_db()
    try:
        sets = ", ".join(f"{k} = ?" for k in kwargs)
        values = list(kwargs.values()) + [job_id]
        await db.execute(f"UPDATE scrape_jobs SET {sets} WHERE id = ?", values)
        await db.commit()
    finally:
        await db.close()


async def _update_step(job_id: str, step: str, progress: float):
    """Update job step and progress."""
    await _update_job(job_id, current_step=step, progress=progress)
    await progress_manager.send_progress(job_id, "processing", progress, step)


async def _store_pages(job_id: str, pages: List[Dict]):
    """Store scraped pages in database."""
    db = await get_db()
    try:
        for page in pages:
            await db.execute(
                """INSERT INTO scraped_pages (job_id, url, title, content_text, content_html,
                   status_code, word_count)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    job_id,
                    page.get("url", ""),
                    page.get("title"),
                    page.get("text"),
                    page.get("html"),
                    page.get("status_code"),
                    page.get("word_count", 0),
                ),
            )
        await db.commit()
    finally:
        await db.close()


async def _store_extracted_data(job_id: str, data: Dict[str, List[Dict]]):
    """Store extracted data in database."""
    db = await get_db()
    try:
        for page_url, fields in data.items():
            for field in fields:
                await db.execute(
                    """INSERT INTO extracted_data (job_id, page_url, field_name, field_value,
                       selector, extraction_method, confidence)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (
                        job_id,
                        page_url,
                        field.get("field_name", ""),
                        field.get("field_value"),
                        field.get("selector"),
                        field.get("extraction_method", "css"),
                        field.get("confidence"),
                    ),
                )
        await db.commit()
    finally:
        await db.close()


async def _store_analysis(job_id: str, analysis_type: str, data: Any):
    """Store analysis result in database."""
    db = await get_db()
    try:
        await db.execute(
            "INSERT INTO analysis_results (job_id, analysis_type, result_data) VALUES (?, ?, ?)",
            (job_id, analysis_type, json.dumps(data, default=str)),
        )
        await db.commit()
    finally:
        await db.close()
