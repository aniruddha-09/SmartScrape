"""Input validation utilities."""

import re
from urllib.parse import urlparse
from typing import Optional


def validate_url(url: str) -> bool:
    """Validate that a string is a proper HTTP/HTTPS URL."""
    try:
        parsed = urlparse(url)
        return parsed.scheme in ("http", "https") and bool(parsed.netloc)
    except Exception:
        return False


def validate_css_selector(selector: str) -> bool:
    """Basic validation of a CSS selector string."""
    if not selector or not selector.strip():
        return False

    # Check for obviously invalid patterns
    invalid_patterns = [
        r"[<>{}]",  # HTML/CSS block chars
        r"^\s*$",   # Empty
    ]
    for pattern in invalid_patterns:
        if re.search(pattern, selector):
            return False

    return True


def validate_cron(expression: str) -> bool:
    """Basic validation of a cron expression (5 fields)."""
    parts = expression.strip().split()
    if len(parts) != 5:
        return False

    ranges = [
        (0, 59),   # minute
        (0, 23),   # hour
        (1, 31),   # day of month
        (1, 12),   # month
        (0, 7),    # day of week (0 and 7 = Sunday)
    ]

    for part, (min_val, max_val) in zip(parts, ranges):
        if part == "*":
            continue
        if "/" in part:
            base, step = part.split("/", 1)
            if base != "*":
                try:
                    val = int(base)
                    if not (min_val <= val <= max_val):
                        return False
                except ValueError:
                    return False
            try:
                int(step)
            except ValueError:
                return False
        elif "-" in part:
            try:
                start, end = part.split("-", 1)
                if not (min_val <= int(start) <= max_val):
                    return False
                if not (min_val <= int(end) <= max_val):
                    return False
            except ValueError:
                return False
        elif "," in part:
            for sub in part.split(","):
                try:
                    val = int(sub.strip())
                    if not (min_val <= val <= max_val):
                        return False
                except ValueError:
                    return False
        else:
            try:
                val = int(part)
                if not (min_val <= val <= max_val):
                    return False
            except ValueError:
                return False

    return True


def sanitize_filename(name: str) -> str:
    """Sanitize a string for use as a filename."""
    # Remove or replace unsafe characters
    sanitized = re.sub(r'[<>:"/\\|?*]', "_", name)
    sanitized = re.sub(r"\s+", "_", sanitized)
    sanitized = sanitized.strip("._")
    return sanitized[:200] or "export"
