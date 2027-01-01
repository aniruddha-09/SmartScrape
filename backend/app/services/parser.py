"""HTML parsing and content extraction service."""

import logging
import re
from typing import Any, Dict, List, Optional

from bs4 import BeautifulSoup, Tag

logger = logging.getLogger(__name__)


def parse_html(html: str) -> BeautifulSoup:
    """Parse HTML into BeautifulSoup object."""
    return BeautifulSoup(html, "html.parser")


def extract_text(html: str, clean: bool = True) -> str:
    """
    Extract clean text content from HTML.

    Removes scripts, styles, nav, footer, ads.
    """
    soup = parse_html(html)

    # Remove non-content elements
    for tag_name in ["script", "style", "nav", "footer", "header", "aside", "noscript"]:
        for tag in soup.find_all(tag_name):
            tag.decompose()

    # Remove common ad/widget classes
    ad_patterns = re.compile(
        r"(ad[-_]?|banner|sidebar|widget|popup|modal|cookie|newsletter|social[-_]share)",
        re.IGNORECASE,
    )
    for tag in soup.find_all(class_=ad_patterns):
        tag.decompose()
    for tag in soup.find_all(id=ad_patterns):
        tag.decompose()

    text = soup.get_text(separator="\n")

    if clean:
        # Normalize whitespace
        lines = [line.strip() for line in text.splitlines()]
        lines = [line for line in lines if line]
        text = "\n".join(lines)

    return text


def extract_title(html: str) -> Optional[str]:
    """Extract page title."""
    soup = parse_html(html)

    # Try og:title first
    og_title = soup.find("meta", property="og:title")
    if og_title and og_title.get("content"):
        return og_title["content"].strip()

    # Try <title> tag
    if soup.title and soup.title.string:
        return soup.title.string.strip()

    # Try <h1>
    h1 = soup.find("h1")
    if h1:
        return h1.get_text(strip=True)

    return None


def extract_metadata(html: str) -> Dict[str, Any]:
    """Extract page metadata (description, keywords, OG tags, etc.)."""
    soup = parse_html(html)
    meta = {}

    # Standard meta tags
    for tag in soup.find_all("meta"):
        name = tag.get("name", tag.get("property", "")).lower()
        content = tag.get("content", "")

        if name and content:
            meta[name] = content

    # Canonical URL
    canonical = soup.find("link", rel="canonical")
    if canonical and canonical.get("href"):
        meta["canonical_url"] = canonical["href"]

    # Language
    html_tag = soup.find("html")
    if html_tag and html_tag.get("lang"):
        meta["language"] = html_tag["lang"]

    return meta


def extract_by_selectors(
    html: str,
    selectors: List[Dict[str, Any]],
) -> Dict[str, List[str]]:
    """
    Extract data using CSS selectors.

    Args:
        html: Raw HTML
        selectors: List of {"name": str, "selector": str, "attribute": str|None, "multiple": bool}

    Returns:
        Dict mapping field names to extracted values.
    """
    soup = parse_html(html)
    results = {}

    for sel_config in selectors:
        name = sel_config["name"]
        selector = sel_config["selector"]
        attribute = sel_config.get("attribute")
        multiple = sel_config.get("multiple", True)

        try:
            if multiple:
                elements = soup.select(selector)
            else:
                elem = soup.select_one(selector)
                elements = [elem] if elem else []

            values = []
            for elem in elements:
                if attribute:
                    val = elem.get(attribute, "")
                else:
                    val = elem.get_text(strip=True)
                if val:
                    values.append(val)

            results[name] = values
        except Exception as e:
            logger.warning("Selector extraction failed for '%s': %s", name, e)
            results[name] = []

    return results


def extract_tables(html: str) -> List[Dict[str, Any]]:
    """Extract all tables from HTML as structured data."""
    soup = parse_html(html)
    tables = []

    for table_tag in soup.find_all("table"):
        table_data = {"headers": [], "rows": []}

        # Extract headers
        header_row = table_tag.find("thead")
        if header_row:
            headers = [th.get_text(strip=True) for th in header_row.find_all(["th", "td"])]
            table_data["headers"] = headers
        else:
            # Try first row as header
            first_row = table_tag.find("tr")
            if first_row:
                ths = first_row.find_all("th")
                if ths:
                    table_data["headers"] = [th.get_text(strip=True) for th in ths]

        # Extract rows
        tbody = table_tag.find("tbody") or table_tag
        for tr in tbody.find_all("tr"):
            cells = [td.get_text(strip=True) for td in tr.find_all(["td", "th"])]
            if cells and cells != table_data["headers"]:
                table_data["rows"].append(cells)

        if table_data["rows"]:
            tables.append(table_data)

    return tables


def extract_links(html: str, base_url: str = "") -> List[Dict[str, str]]:
    """Extract all links with text and URL."""
    from urllib.parse import urljoin

    soup = parse_html(html)
    links = []
    seen = set()

    for a_tag in soup.find_all("a", href=True):
        href = a_tag["href"]
        if base_url:
            href = urljoin(base_url, href)

        if href in seen or not href.startswith(("http://", "https://")):
            continue
        seen.add(href)

        text = a_tag.get_text(strip=True)
        links.append({"text": text or href, "url": href})

    return links


def extract_images(html: str, base_url: str = "") -> List[Dict[str, str]]:
    """Extract all images with src and alt text."""
    from urllib.parse import urljoin

    soup = parse_html(html)
    images = []
    seen = set()

    for img_tag in soup.find_all("img"):
        src = img_tag.get("src", img_tag.get("data-src", ""))
        if not src:
            continue

        if base_url:
            src = urljoin(base_url, src)

        if src in seen:
            continue
        seen.add(src)

        images.append({
            "src": src,
            "alt": img_tag.get("alt", ""),
            "title": img_tag.get("title", ""),
        })

    return images


def extract_structured_data(html: str) -> List[Dict[str, Any]]:
    """Extract JSON-LD and microdata structured data."""
    import json

    soup = parse_html(html)
    results = []

    # JSON-LD
    for script_tag in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script_tag.string)
            results.append({"type": "json-ld", "data": data})
        except (json.JSONDecodeError, TypeError):
            pass

    return results
