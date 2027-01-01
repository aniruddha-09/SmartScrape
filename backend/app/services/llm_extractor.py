"""LLM-powered data extraction using natural language queries."""

import json
import logging
import re
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

_model = None
_tokenizer = None


def _load_model():
    """Lazy-load the text generation model."""
    global _model, _tokenizer

    if _model is not None:
        return _model, _tokenizer

    try:
        from transformers import pipeline, AutoTokenizer, AutoModelForSeq2SeqLM

        model_name = "google/flan-t5-base"
        logger.info("Loading LLM extraction model: %s", model_name)

        _tokenizer = AutoTokenizer.from_pretrained(model_name)
        _model = pipeline(
            "text2text-generation",
            model=model_name,
            tokenizer=_tokenizer,
            max_new_tokens=512,
            device=-1,  # CPU
        )
        logger.info("LLM extraction model loaded")
        return _model, _tokenizer
    except Exception as e:
        logger.error("Failed to load LLM model: %s", e)
        raise


def extract_with_llm(
    text: str,
    query: str,
    max_input_length: int = 2048,
) -> List[Dict[str, Any]]:
    """
    Extract structured data from text using a natural language query.

    Args:
        text: The text content to extract from
        query: Natural language extraction query (e.g., "Extract all product names and prices")
        max_input_length: Maximum input text length

    Returns:
        List of extracted data dictionaries
    """
    model, tokenizer = _load_model()

    # Truncate text if needed
    if len(text) > max_input_length:
        text = text[:max_input_length]

    prompt = f"""Extract the following from the text below and return as a structured list.

Query: {query}

Text:
{text}

Extracted data (one item per line, format: field1: value1 | field2: value2):"""

    try:
        result = model(prompt)
        raw_output = result[0]["generated_text"]
        return _parse_extraction_output(raw_output, query)
    except Exception as e:
        logger.error("LLM extraction failed: %s", e)
        return []


def _parse_extraction_output(output: str, query: str) -> List[Dict[str, Any]]:
    """Parse LLM extraction output into structured data."""
    results = []

    for line in output.strip().split("\n"):
        line = line.strip()
        if not line or line.startswith("---"):
            continue

        # Try pipe-separated format: field1: value1 | field2: value2
        if "|" in line:
            item = {}
            for part in line.split("|"):
                part = part.strip()
                if ":" in part:
                    key, val = part.split(":", 1)
                    item[key.strip()] = val.strip()
            if item:
                results.append(item)
        elif ":" in line:
            # Simple key: value
            key, val = line.split(":", 1)
            results.append({key.strip(): val.strip()})
        else:
            results.append({"value": line})

    return results


def extract_with_patterns(text: str, query: str) -> List[Dict[str, Any]]:
    """
    Fallback extraction using regex patterns for common data types.

    Handles: emails, phone numbers, prices, dates, URLs.
    """
    results = []
    query_lower = query.lower()

    patterns = {
        "email": r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",
        "phone": r"[\+]?[(]?[0-9]{1,4}[)]?[-\s\.]?[0-9]{1,4}[-\s\.]?[0-9]{1,9}",
        "price": r"\$[\d,]+\.?\d*|\€[\d,]+\.?\d*|£[\d,]+\.?\d*|[\d,]+\.?\d*\s*(?:USD|EUR|GBP|INR)",
        "url": r"https?://[^\s<>\"']+",
        "date": r"\b\d{1,2}[-/]\d{1,2}[-/]\d{2,4}\b|\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s*\d{2,4}\b",
        "percentage": r"\d+\.?\d*\s*%",
    }

    # Determine which patterns to use based on query
    active_patterns = {}
    for name, pattern in patterns.items():
        if name in query_lower or (
            name == "email" and any(w in query_lower for w in ["email", "contact", "mail"])
        ) or (
            name == "phone" and any(w in query_lower for w in ["phone", "tel", "number", "contact"])
        ) or (
            name == "price" and any(w in query_lower for w in ["price", "cost", "amount", "$", "€", "£"])
        ):
            active_patterns[name] = pattern

    # If no specific patterns matched, try all
    if not active_patterns:
        active_patterns = patterns

    for name, pattern in active_patterns.items():
        matches = re.findall(pattern, text)
        for match in matches:
            results.append({
                "type": name,
                "value": match.strip(),
                "extraction_method": "pattern",
            })

    return results


def classify_content(text: str) -> Dict[str, Any]:
    """
    Classify the type and topic of web content.

    Returns content type, topic, and key entities.
    """
    model, _ = _load_model()

    # Truncate
    sample = text[:1500] if len(text) > 1500 else text

    prompt = f"""Classify this web page content. Return the category, topic, and language.

Text:
{sample}

Classification (category, topic, language):"""

    try:
        result = model(prompt)
        output = result[0]["generated_text"].strip()

        # Parse classification
        classification = {"raw": output}
        parts = output.split(",")
        if len(parts) >= 1:
            classification["category"] = parts[0].strip()
        if len(parts) >= 2:
            classification["topic"] = parts[1].strip()
        if len(parts) >= 3:
            classification["language"] = parts[2].strip()

        return classification
    except Exception as e:
        logger.error("Content classification failed: %s", e)
        return {"category": "unknown", "topic": "unknown", "language": "unknown"}
