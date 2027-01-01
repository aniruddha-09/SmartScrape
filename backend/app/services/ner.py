"""Named Entity Recognition service."""

import logging
from collections import Counter
from typing import List, Dict, Any

from app.core.config import settings

logger = logging.getLogger(__name__)

_ner_pipeline = None


def _load_ner():
    """Lazy-load NER pipeline."""
    global _ner_pipeline

    if _ner_pipeline is not None:
        return _ner_pipeline

    from transformers import pipeline

    logger.info("Loading NER model: %s", settings.ner_model)
    _ner_pipeline = pipeline(
        "ner",
        model=settings.ner_model,
        aggregation_strategy="simple",
        device=-1,
    )
    logger.info("NER model loaded")
    return _ner_pipeline


# Entity label mapping
LABEL_MAP = {
    "PER": "Person",
    "ORG": "Organization",
    "LOC": "Location",
    "MISC": "Miscellaneous",
    "B-PER": "Person",
    "I-PER": "Person",
    "B-ORG": "Organization",
    "I-ORG": "Organization",
    "B-LOC": "Location",
    "I-LOC": "Location",
    "B-MISC": "Miscellaneous",
    "I-MISC": "Miscellaneous",
}


def extract_entities(text: str, max_length: int = 5000) -> List[Dict[str, Any]]:
    """
    Extract named entities from text.

    Args:
        text: Text to analyze
        max_length: Max text length (truncated if longer)

    Returns:
        List of unique entities with type, score, and count
    """
    if not text or not text.strip():
        return []

    ner = _load_ner()

    # Truncate if needed (NER models have input limits)
    if len(text) > max_length:
        text = text[:max_length]

    try:
        # Run NER
        raw_entities = ner(text)

        # Aggregate and deduplicate
        entity_counter = Counter()
        entity_scores = {}
        entity_labels = {}

        for entity in raw_entities:
            name = entity["word"].strip()
            label = LABEL_MAP.get(entity["entity_group"], entity["entity_group"])
            score = entity["score"]

            # Skip very short or low-confidence entities
            if len(name) < 2 or score < 0.5:
                continue

            # Clean up tokenizer artifacts
            name = name.replace("##", "").strip()
            if not name:
                continue

            key = (name.lower(), label)
            entity_counter[key] += 1

            # Keep highest score
            if key not in entity_scores or score > entity_scores[key]:
                entity_scores[key] = score
                entity_labels[key] = (name, label)

        # Build results
        results = []
        for key, count in entity_counter.most_common(50):
            name, label = entity_labels[key]
            results.append({
                "text": name,
                "label": label,
                "score": round(entity_scores[key], 4),
                "count": count,
            })

        return results

    except Exception as e:
        logger.error("NER extraction failed: %s", e)
        return []


def extract_entities_batch(texts: List[str]) -> Dict[str, List[Dict[str, Any]]]:
    """Extract entities from multiple texts and aggregate."""
    all_entities = Counter()
    all_scores = {}
    all_labels = {}
    entity_pages = {}

    for i, text in enumerate(texts):
        entities = extract_entities(text)
        for entity in entities:
            key = (entity["text"].lower(), entity["label"])
            all_entities[key] += entity["count"]

            if key not in all_scores or entity["score"] > all_scores[key]:
                all_scores[key] = entity["score"]
                all_labels[key] = (entity["text"], entity["label"])

            if key not in entity_pages:
                entity_pages[key] = []
            entity_pages[key].append(i)

    results = []
    for key, count in all_entities.most_common(100):
        name, label = all_labels[key]
        results.append({
            "text": name,
            "label": label,
            "score": round(all_scores[key], 4),
            "count": count,
            "page_indices": entity_pages[key],
        })

    return {"entities": results}
