"""HTTP fetcher with robots.txt compliance and rate limiting."""

import asyncio
import logging
import re
from typing import Dict, Optional, Tuple
from urllib.parse import urlparse, urljoin
from urllib.robotparser import RobotFileParser

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

# Per-domain rate limiting
_domain_locks: Dict[str, asyncio.Lock] = {}
_domain_last_fetch: Dict[str, float] = {}
_robots_cache: Dict[str, RobotFileParser] = {}

MIN_CRAWL_DELAY = 1.0  # seconds between requests to same domain


def _get_domain(url: str) -> str:
    """Extract domain from URL."""
    parsed = urlparse(url)
    return parsed.netloc


async def _get_domain_lock(domain: str) -> asyncio.Lock:
    """Get or create a lock for a domain."""
    if domain not in _domain_locks:
        _domain_locks[domain] = asyncio.Lock()
    return _domain_locks[domain]


async def check_robots_txt(url: str) -> bool:
    """Check if URL is allowed by robots.txt."""
    if not settings.respect_robots_txt:
        return True

    parsed = urlparse(url)
    domain = parsed.netloc
    robots_url = f"{parsed.scheme}://{domain}/robots.txt"

    if domain in _robots_cache:
        rp = _robots_cache[domain]
        return rp.can_fetch(settings.default_user_agent, url)

    try:
        async with httpx.AsyncClient(timeout=10, verify=False) as client:
            resp = await client.get(robots_url)
            rp = RobotFileParser()
            rp.parse(resp.text.splitlines())
            _robots_cache[domain] = rp
            return rp.can_fetch(settings.default_user_agent, url)
    except Exception:
        # If robots.txt can't be fetched, allow
        return True


async def fetch_page(
    url: str,
    headers: Optional[Dict[str, str]] = None,
    proxy: Optional[str] = None,
    timeout: int = 30,
) -> Tuple[str, int, Dict[str, str]]:
    """
    Fetch a web page with rate limiting and robots.txt compliance.

    Returns:
        Tuple of (html_content, status_code, response_headers)
    """
    domain = _get_domain(url)
    lock = await _get_domain_lock(domain)

    async with lock:
        # Rate limit per domain
        import time

        now = time.monotonic()
        last = _domain_last_fetch.get(domain, 0)
        delay = MIN_CRAWL_DELAY - (now - last)
        if delay > 0:
            await asyncio.sleep(delay)

        # Check robots.txt
        if not await check_robots_txt(url):
            raise PermissionError(f"URL blocked by robots.txt: {url}")

        # Build headers
        request_headers = {
            "User-Agent": settings.default_user_agent,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
        }
        if headers:
            request_headers.update(headers)

        # Fetch
        try:
            async with httpx.AsyncClient(
                timeout=timeout,
                follow_redirects=True,
                verify=False,
                proxy=proxy,
            ) as client:
                response = await client.get(url, headers=request_headers)
                _domain_last_fetch[domain] = time.monotonic()

                response.raise_for_status()

                return (
                    response.text,
                    response.status_code,
                    dict(response.headers),
                )
        except httpx.TimeoutException:
            raise TimeoutError(f"Request timed out after {timeout}s: {url}")
        except httpx.HTTPStatusError as e:
            raise ConnectionError(
                f"HTTP {e.response.status_code} for {url}: {e.response.reason_phrase}"
            )
        except httpx.RequestError as e:
            raise ConnectionError(f"Failed to fetch {url}: {e}")


async def fetch_page_js(
    url: str,
    timeout: int = 30000,
) -> Tuple[str, int]:
    """
    Fetch a JavaScript-rendered page using Playwright.

    Returns:
        Tuple of (rendered_html, status_code)
    """
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        raise ImportError(
            "Playwright not installed. Install with: pip install playwright && playwright install chromium"
        )

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=settings.playwright_headless)
        try:
            page = await browser.new_page(
                user_agent=settings.default_user_agent,
            )
            response = await page.goto(url, timeout=timeout, wait_until="networkidle")
            status = response.status if response else 200

            # Wait for dynamic content
            await page.wait_for_timeout(2000)

            html = await page.content()
            return html, status
        finally:
            await browser.close()


def discover_links(html: str, base_url: str, same_domain: bool = True, pattern: Optional[str] = None) -> list:
    """
    Discover links in HTML content.

    Args:
        html: Raw HTML string
        base_url: Base URL for resolving relative links
        same_domain: Only return links from the same domain
        pattern: Optional regex pattern to filter URLs
    """
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, "html.parser")
    base_domain = _get_domain(base_url)
    links = set()

    for tag in soup.find_all("a", href=True):
        href = tag["href"]
        absolute = urljoin(base_url, href)
        parsed = urlparse(absolute)

        # Skip non-http
        if parsed.scheme not in ("http", "https"):
            continue

        # Same domain filter
        if same_domain and parsed.netloc != base_domain:
            continue

        # Pattern filter
        if pattern and not re.search(pattern, absolute):
            continue

        # Remove fragment
        clean = parsed._replace(fragment="").geturl()
        links.add(clean)

    return sorted(links)


def find_pagination_link(html: str, base_url: str, selector: Optional[str] = None) -> Optional[str]:
    """Find next page link using selector or common patterns."""
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, "html.parser")

    # Try explicit selector first
    if selector:
        tag = soup.select_one(selector)
        if tag and tag.get("href"):
            return urljoin(base_url, tag["href"])

    # Common pagination patterns
    patterns = [
        'a[rel="next"]',
        'a.next',
        'a.pagination-next',
        'li.next a',
        'a[aria-label="Next"]',
        'a[aria-label="Next page"]',
        '.pagination a:last-child',
    ]

    for pat in patterns:
        tag = soup.select_one(pat)
        if tag and tag.get("href"):
            return urljoin(base_url, tag["href"])

    # Look for "Next" text in links
    for a_tag in soup.find_all("a"):
        text = a_tag.get_text(strip=True).lower()
        if text in ("next", "next page", "next →", "›", "»"):
            href = a_tag.get("href")
            if href:
                return urljoin(base_url, href)

    return None
