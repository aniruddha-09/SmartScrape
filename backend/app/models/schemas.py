"""Pydantic models for request/response validation."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, HttpUrl


# --- Auth ---

class UserRegister(BaseModel):
    email: str = Field(..., min_length=5)
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=6)


class UserLogin(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: int
    username: str


class UserProfile(BaseModel):
    id: int
    username: str
    email: str


# --- Scrape Job ---

class SelectorConfig(BaseModel):
    """CSS selector-based extraction configuration."""
    name: str
    selector: str
    attribute: Optional[str] = None  # e.g., "href", "src", None for text
    multiple: bool = True


class ExtractionConfig(BaseModel):
    """Configuration for data extraction."""
    selectors: Optional[List[SelectorConfig]] = None
    natural_language_query: Optional[str] = None  # LLM-based extraction
    extract_links: bool = False
    extract_images: bool = False
    extract_tables: bool = False
    extract_metadata: bool = True


class CrawlConfig(BaseModel):
    """Configuration for multi-page crawling."""
    max_pages: int = Field(default=10, ge=1, le=100)
    max_depth: int = Field(default=2, ge=1, le=5)
    same_domain_only: bool = True
    url_pattern: Optional[str] = None  # regex pattern for URLs to follow
    pagination_selector: Optional[str] = None  # CSS selector for next page


class ScrapeRequest(BaseModel):
    """Request to start a scrape job."""
    url: str
    job_type: str = Field(default="single", pattern="^(single|crawl)$")
    extraction: Optional[ExtractionConfig] = None
    crawl: Optional[CrawlConfig] = None
    enable_js: bool = False  # Use Playwright for JS rendering
    custom_headers: Optional[Dict[str, str]] = None
    proxy: Optional[str] = None
    timeout: int = Field(default=30, ge=5, le=120)
    enable_analysis: bool = True
    custom_prompt: Optional[str] = None  # Custom summarization prompt


class ScrapeJobStatus(BaseModel):
    """Status of a scrape job."""
    id: str
    url: str
    job_type: str
    status: str
    progress: float
    current_step: Optional[str] = None
    pages_scraped: int = 0
    error: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None


class ScrapedPageResult(BaseModel):
    """Result for a single scraped page."""
    url: str
    title: Optional[str] = None
    word_count: int = 0
    status_code: Optional[int] = None
    content_preview: Optional[str] = None


class ExtractedField(BaseModel):
    """A single extracted data field."""
    field_name: str
    field_value: Optional[str] = None
    selector: Optional[str] = None
    extraction_method: str = "css"
    confidence: Optional[float] = None


class AnalysisResult(BaseModel):
    """Analysis result."""
    analysis_type: str
    data: Any


class ScrapeResult(BaseModel):
    """Full result of a completed scrape job."""
    job: ScrapeJobStatus
    pages: List[ScrapedPageResult]
    extracted_data: Dict[str, List[ExtractedField]]
    analysis: List[AnalysisResult]


# --- Analysis ---

class EntityResult(BaseModel):
    """Named entity extraction result."""
    text: str
    label: str
    score: float
    count: int = 1


class SummaryResult(BaseModel):
    """Summarization result."""
    summary: str
    word_count: int
    original_word_count: int
    compression_ratio: float


class TrendItem(BaseModel):
    """A detected trend across pages."""
    topic: str
    frequency: int
    pages: List[str]
    context_snippets: List[str]


class SimilarityPair(BaseModel):
    """Similarity between two pages."""
    page_a: str
    page_b: str
    similarity: float


class ComparisonResult(BaseModel):
    """Page comparison/trend analysis result."""
    trends: List[TrendItem]
    similarities: List[SimilarityPair]
    unique_topics: Dict[str, List[str]]


# --- Search ---

class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1)
    job_id: str
    top_k: int = Field(default=5, ge=1, le=20)


class SearchResult(BaseModel):
    page_url: str
    snippet: str
    score: float


class SearchResponse(BaseModel):
    query: str
    results: List[SearchResult]


# --- Diff ---

class DiffResult(BaseModel):
    """Difference between two scrape versions."""
    added: List[str]
    removed: List[str]
    changed: List[Dict[str, str]]
    similarity: float


# --- Export ---

class ExportRequest(BaseModel):
    """Export request."""
    job_id: str
    format: str = Field(default="json", pattern="^(json|csv|excel|markdown|pdf)$")
    include_analysis: bool = True
    include_raw_content: bool = False


# --- Schedule ---

class ScheduleCreate(BaseModel):
    """Create a scheduled scrape."""
    url: str
    cron_expression: str
    config: Optional[Dict[str, Any]] = None


class ScheduleResponse(BaseModel):
    """Scheduled scrape response."""
    id: int
    url: str
    cron_expression: str
    enabled: bool
    last_run: Optional[datetime] = None
    next_run: Optional[datetime] = None
    created_at: datetime


# --- Batch ---

class BatchScrapeRequest(BaseModel):
    """Batch scrape request."""
    urls: List[str] = Field(..., min_length=1, max_length=50)
    extraction: Optional[ExtractionConfig] = None
    enable_js: bool = False
    enable_analysis: bool = True


class BatchScrapeResponse(BaseModel):
    """Batch scrape response."""
    batch_id: str
    job_ids: List[str]
    total: int


# --- Jobs List ---

class JobsListResponse(BaseModel):
    """Paginated jobs list."""
    jobs: List[ScrapeJobStatus]
    total: int
    page: int
    per_page: int
