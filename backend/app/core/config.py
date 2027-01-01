"""Application configuration with environment variable support."""

from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Application
    app_name: str = "SmartScrape"
    app_version: str = "1.0.0"
    debug: bool = False
    host: str = "0.0.0.0"
    port: int = 8000

    # Database
    database_url: str = "sqlite+aiosqlite:///./smartscrape.db"

    # Auth
    jwt_secret: str = "smartscrape-dev-secret-change-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 1440  # 24 hours

    # Redis
    redis_url: Optional[str] = None

    # Scraping
    max_concurrent_scrapes: int = 5
    default_timeout: int = 30
    max_pages_per_job: int = 100
    respect_robots_txt: bool = True
    default_user_agent: str = (
        "SmartScrape/1.0 (+https://github.com/aniruddha-09/SmartScrape)"
    )

    # Rate limiting
    rate_limit_requests: int = 60
    rate_limit_window: int = 60  # seconds

    # AI Models
    summarization_model: str = "facebook/bart-large-cnn"
    ner_model: str = "dslim/bert-base-NER"
    embedding_model: str = "all-MiniLM-L6-v2"

    # Storage
    upload_dir: str = "./scraped_data"
    export_dir: str = "./exports"
    max_content_size: int = 10_485_760  # 10 MB

    # Playwright
    playwright_headless: bool = True
    playwright_timeout: int = 30000  # ms

    model_config = {"env_prefix": "SMARTSCRAPE_", "env_file": ".env"}


settings = Settings()
