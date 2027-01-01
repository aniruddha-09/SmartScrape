"""Content diff detection between scrape versions."""

import difflib
import logging
from typing import Dict, List

logger = logging.getLogger(__name__)


def compute_diff(
    old_text: str,
    new_text: str,
    context_lines: int = 3,
) -> Dict:
    """
    Compute differences between two versions of page content.

    Args:
        old_text: Previous version text
        new_text: Current version text
        context_lines: Lines of context around changes

    Returns:
        Dict with added, removed, changed lines and similarity ratio
    """
    old_lines = old_text.splitlines()
    new_lines = new_text.splitlines()

    # Compute similarity ratio
    matcher = difflib.SequenceMatcher(None, old_text, new_text)
    similarity = round(matcher.ratio(), 4)

    # Get unified diff
    diff = list(difflib.unified_diff(
        old_lines,
        new_lines,
        lineterm="",
        n=context_lines,
    ))

    added = []
    removed = []
    changed = []

    for line in diff:
        if line.startswith("+++") or line.startswith("---") or line.startswith("@@"):
            continue
        if line.startswith("+"):
            added.append(line[1:])
        elif line.startswith("-"):
            removed.append(line[1:])

    # Detect changed lines (paired additions/removals)
    ops = matcher.get_opcodes()
    for op, i1, i2, j1, j2 in ops:
        if op == "replace":
            old_section = "\n".join(old_lines[i1:i2])
            new_section = "\n".join(new_lines[j1:j2])
            changed.append({
                "old": old_section,
                "new": new_section,
            })

    return {
        "added": added[:100],  # Limit output size
        "removed": removed[:100],
        "changed": changed[:50],
        "similarity": similarity,
        "total_additions": len(added),
        "total_removals": len(removed),
        "total_changes": len(changed),
    }


def compute_structural_diff(
    old_html: str,
    new_html: str,
) -> Dict:
    """
    Compare structural changes in HTML (headings, links, images).
    """
    from app.services.parser import parse_html

    old_soup = parse_html(old_html)
    new_soup = parse_html(new_html)

    def _extract_structure(soup):
        return {
            "headings": [h.get_text(strip=True) for h in soup.find_all(["h1", "h2", "h3"])],
            "links": [a.get("href", "") for a in soup.find_all("a", href=True)],
            "images": [img.get("src", "") for img in soup.find_all("img", src=True)],
            "forms": len(soup.find_all("form")),
            "tables": len(soup.find_all("table")),
        }

    old_struct = _extract_structure(old_soup)
    new_struct = _extract_structure(new_soup)

    changes = {}
    for key in old_struct:
        if isinstance(old_struct[key], list):
            added = [x for x in new_struct[key] if x not in old_struct[key]]
            removed = [x for x in old_struct[key] if x not in new_struct[key]]
            if added or removed:
                changes[key] = {"added": added, "removed": removed}
        else:
            if old_struct[key] != new_struct[key]:
                changes[key] = {"old": old_struct[key], "new": new_struct[key]}

    return {
        "structural_changes": changes,
        "has_changes": bool(changes),
    }
