"""Content summarization service using transformer models."""

import logging
from typing import Optional

from app.core.config import settings

logger = logging.getLogger(__name__)

_summarizer = None


def _load_summarizer():
    """Lazy-load the summarization pipeline."""
    global _summarizer

    if _summarizer is not None:
        return _summarizer

    from transformers import pipeline

    logger.info("Loading summarization model: %s", settings.summarization_model)
    _summarizer = pipeline(
        "summarization",
        model=settings.summarization_model,
        device=-1,  # CPU
    )
    logger.info("Summarization model loaded")
    return _summarizer


def summarize_text(
    text: str,
    max_length: int = 200,
    min_length: int = 50,
    custom_prompt: Optional[str] = None,
) -> dict:
    """
    Summarize text content.

    Uses hierarchical chunking for long texts:
    1. Split into chunks within model's max input
    2. Summarize each chunk
    3. Merge summaries and summarize again if needed

    Args:
        text: Text to summarize
        max_length: Max summary length in tokens
        min_length: Min summary length in tokens
        custom_prompt: Optional custom prompt to prepend

    Returns:
        Dict with summary, word counts, compression ratio
    """
    if not text or not text.strip():
        return {
            "summary": "",
            "word_count": 0,
            "original_word_count": 0,
            "compression_ratio": 0.0,
        }

    original_words = len(text.split())

    # Prepend custom prompt if provided
    if custom_prompt:
        text = f"{custom_prompt}\n\n{text}"

    summarizer = _load_summarizer()

    # Chunk text for model input limit (BART handles ~1024 tokens ≈ ~800 words)
    max_chunk_words = 800
    words = text.split()

    if len(words) <= max_chunk_words:
        # Single pass
        summary = _run_summarizer(summarizer, text, max_length, min_length)
    else:
        # Hierarchical: chunk → summarize → merge → summarize
        chunks = _split_into_chunks(text, max_chunk_words)
        chunk_summaries = []

        for chunk in chunks:
            chunk_summary = _run_summarizer(
                summarizer, chunk, max_length=150, min_length=30
            )
            chunk_summaries.append(chunk_summary)

        merged = " ".join(chunk_summaries)

        # If merged is still long, summarize again
        if len(merged.split()) > max_chunk_words:
            summary = summarize_text(merged, max_length, min_length)["summary"]
        else:
            summary = _run_summarizer(summarizer, merged, max_length, min_length)

    summary_words = len(summary.split())
    compression = summary_words / original_words if original_words > 0 else 0.0

    return {
        "summary": summary,
        "word_count": summary_words,
        "original_word_count": original_words,
        "compression_ratio": round(compression, 4),
    }


def _run_summarizer(summarizer, text: str, max_length: int, min_length: int) -> str:
    """Run the summarization pipeline on text."""
    try:
        # Ensure min < max
        effective_min = min(min_length, max_length - 10)
        effective_min = max(effective_min, 10)

        result = summarizer(
            text,
            max_length=max_length,
            min_length=effective_min,
            do_sample=False,
            truncation=True,
        )
        return result[0]["summary_text"]
    except Exception as e:
        logger.error("Summarization error: %s", e)
        # Fallback: return first N sentences
        sentences = text.split(".")
        return ". ".join(sentences[:3]).strip() + "."


def _split_into_chunks(text: str, max_words: int) -> list:
    """Split text into chunks, trying to break at paragraph/sentence boundaries."""
    paragraphs = text.split("\n\n")
    chunks = []
    current_chunk = []
    current_words = 0

    for para in paragraphs:
        para_words = len(para.split())

        if current_words + para_words > max_words and current_chunk:
            chunks.append("\n\n".join(current_chunk))
            current_chunk = []
            current_words = 0

        if para_words > max_words:
            # Split large paragraph by sentences
            sentences = para.split(". ")
            for sent in sentences:
                sent_words = len(sent.split())
                if current_words + sent_words > max_words and current_chunk:
                    chunks.append("\n\n".join(current_chunk))
                    current_chunk = []
                    current_words = 0
                current_chunk.append(sent)
                current_words += sent_words
        else:
            current_chunk.append(para)
            current_words += para_words

    if current_chunk:
        chunks.append("\n\n".join(current_chunk))

    return chunks
