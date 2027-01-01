"""Trend detection and page comparison using embeddings."""

import logging
from collections import Counter
from typing import Any, Dict, List, Optional

import numpy as np

from app.core.config import settings

logger = logging.getLogger(__name__)

_model = None


def _load_embedding_model():
    """Lazy-load sentence embedding model."""
    global _model

    if _model is not None:
        return _model

    from sentence_transformers import SentenceTransformer

    logger.info("Loading embedding model: %s", settings.embedding_model)
    _model = SentenceTransformer(settings.embedding_model)
    logger.info("Embedding model loaded")
    return _model


def compute_embeddings(texts: List[str]) -> np.ndarray:
    """Compute sentence embeddings for a list of texts."""
    model = _load_embedding_model()
    embeddings = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
    return np.array(embeddings)


def compute_similarity_matrix(texts: List[str]) -> np.ndarray:
    """Compute pairwise cosine similarity matrix."""
    embeddings = compute_embeddings(texts)
    # Cosine similarity = dot product of normalized vectors
    return np.dot(embeddings, embeddings.T)


def detect_trends(
    pages: List[Dict[str, str]],
    min_frequency: int = 2,
) -> Dict[str, Any]:
    """
    Detect trends across multiple scraped pages.

    Args:
        pages: List of {"url": str, "text": str, "title": str}
        min_frequency: Minimum occurrences for a trend

    Returns:
        Dict with trends, similarities, and unique topics per page
    """
    if len(pages) < 2:
        return {"trends": [], "similarities": [], "unique_topics": {}}

    texts = [p.get("text", "") for p in pages]
    urls = [p.get("url", f"page_{i}") for p in pages]

    # 1. Compute page similarities
    sim_matrix = compute_similarity_matrix(texts)
    similarities = []
    for i in range(len(texts)):
        for j in range(i + 1, len(texts)):
            similarities.append({
                "page_a": urls[i],
                "page_b": urls[j],
                "similarity": round(float(sim_matrix[i][j]), 4),
            })
    similarities.sort(key=lambda x: x["similarity"], reverse=True)

    # 2. Extract common topics using keyword frequency
    trends = _extract_keyword_trends(pages, min_frequency)

    # 3. Find unique topics per page
    unique_topics = _find_unique_topics(pages)

    return {
        "trends": trends,
        "similarities": similarities[:20],  # Top 20 pairs
        "unique_topics": unique_topics,
    }


def _extract_keyword_trends(
    pages: List[Dict[str, str]],
    min_frequency: int,
) -> List[Dict[str, Any]]:
    """Extract trending keywords/phrases across pages."""
    import re

    # Common stop words
    stop_words = {
        "the", "a", "an", "is", "are", "was", "were", "be", "been", "being",
        "have", "has", "had", "do", "does", "did", "will", "would", "could",
        "should", "may", "might", "can", "shall", "to", "of", "in", "for",
        "on", "with", "at", "by", "from", "as", "into", "through", "during",
        "before", "after", "above", "below", "between", "and", "but", "or",
        "nor", "not", "so", "yet", "both", "either", "neither", "each",
        "every", "all", "any", "few", "more", "most", "other", "some",
        "such", "no", "only", "own", "same", "than", "too", "very",
        "just", "because", "if", "when", "while", "this", "that", "these",
        "those", "it", "its", "he", "she", "they", "them", "we", "you",
        "i", "me", "my", "our", "your", "their", "what", "which", "who",
        "whom", "how", "about", "up", "out", "also", "then", "there",
        "here", "where", "why", "much", "many", "one", "two",
    }

    keyword_pages = {}
    keyword_contexts = {}

    for page in pages:
        text = page.get("text", "").lower()
        url = page.get("url", "")

        # Extract words (2+ chars, not numbers)
        words = re.findall(r"\b[a-z]{3,}\b", text)
        words = [w for w in words if w not in stop_words]

        # Count per page (deduplicate within page)
        page_keywords = set(words)
        for kw in page_keywords:
            if kw not in keyword_pages:
                keyword_pages[kw] = []
                keyword_contexts[kw] = []
            keyword_pages[kw].append(url)

            # Extract context snippet
            idx = text.find(kw)
            if idx >= 0:
                start = max(0, idx - 40)
                end = min(len(text), idx + len(kw) + 40)
                snippet = text[start:end].strip()
                if snippet not in keyword_contexts[kw]:
                    keyword_contexts[kw].append(snippet)

    # Filter by frequency and sort
    trends = []
    for kw, page_urls in keyword_pages.items():
        if len(page_urls) >= min_frequency:
            trends.append({
                "topic": kw,
                "frequency": len(page_urls),
                "pages": page_urls[:10],
                "context_snippets": keyword_contexts[kw][:3],
            })

    trends.sort(key=lambda x: x["frequency"], reverse=True)
    return trends[:50]


def _find_unique_topics(pages: List[Dict[str, str]]) -> Dict[str, List[str]]:
    """Find topics unique to each page."""
    import re

    stop_words = {
        "the", "a", "an", "is", "are", "was", "were", "have", "has", "had",
        "this", "that", "these", "those", "and", "or", "but", "not", "for",
        "with", "from", "about", "into", "through", "can", "will", "would",
    }

    page_keywords = {}
    all_keywords = Counter()

    for page in pages:
        url = page.get("url", "")
        text = page.get("text", "").lower()
        words = set(re.findall(r"\b[a-z]{4,}\b", text)) - stop_words
        page_keywords[url] = words
        all_keywords.update(words)

    unique = {}
    for url, keywords in page_keywords.items():
        unique_kws = [kw for kw in keywords if all_keywords[kw] == 1]
        unique_kws.sort()
        unique[url] = unique_kws[:20]

    return unique


def semantic_search(
    query: str,
    pages: List[Dict[str, str]],
    top_k: int = 5,
) -> List[Dict[str, Any]]:
    """
    Semantic search across scraped pages.

    Args:
        query: Search query
        pages: List of {"url": str, "text": str}
        top_k: Number of results

    Returns:
        List of search results with score and snippet
    """
    if not pages:
        return []

    model = _load_embedding_model()

    # Encode query and pages
    query_emb = model.encode([query], normalize_embeddings=True)

    # Split pages into chunks for better precision
    chunks = []
    chunk_meta = []
    for page in pages:
        text = page.get("text", "")
        url = page.get("url", "")
        sentences = text.split(". ")

        for i in range(0, len(sentences), 3):
            chunk = ". ".join(sentences[i : i + 3])
            if len(chunk) > 20:
                chunks.append(chunk)
                chunk_meta.append({"url": url, "chunk": chunk})

    if not chunks:
        return []

    chunk_embs = model.encode(chunks, normalize_embeddings=True)

    # Compute similarities
    scores = np.dot(query_emb, chunk_embs.T)[0]
    top_indices = np.argsort(scores)[::-1][:top_k]

    results = []
    seen_urls = set()
    for idx in top_indices:
        meta = chunk_meta[idx]
        if meta["url"] in seen_urls:
            continue
        seen_urls.add(meta["url"])

        results.append({
            "page_url": meta["url"],
            "snippet": meta["chunk"][:300],
            "score": round(float(scores[idx]), 4),
        })

    return results
