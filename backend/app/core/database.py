"""Database setup with SQLite and async support."""

import aiosqlite
import sqlalchemy
from datetime import datetime

metadata = sqlalchemy.MetaData()

# Users table
users_table = sqlalchemy.Table(
    "users",
    metadata,
    sqlalchemy.Column("id", sqlalchemy.Integer, primary_key=True, autoincrement=True),
    sqlalchemy.Column("email", sqlalchemy.String, unique=True, nullable=False),
    sqlalchemy.Column("username", sqlalchemy.String, unique=True, nullable=False),
    sqlalchemy.Column("password_hash", sqlalchemy.String, nullable=False),
    sqlalchemy.Column("created_at", sqlalchemy.DateTime, default=datetime.utcnow),
)

# Scrape jobs table
jobs_table = sqlalchemy.Table(
    "scrape_jobs",
    metadata,
    sqlalchemy.Column("id", sqlalchemy.String, primary_key=True),
    sqlalchemy.Column("user_id", sqlalchemy.Integer, nullable=True),
    sqlalchemy.Column("url", sqlalchemy.String, nullable=False),
    sqlalchemy.Column("job_type", sqlalchemy.String, default="single"),  # single, crawl, scheduled
    sqlalchemy.Column("status", sqlalchemy.String, default="pending"),
    sqlalchemy.Column("progress", sqlalchemy.Float, default=0.0),
    sqlalchemy.Column("current_step", sqlalchemy.String, nullable=True),
    sqlalchemy.Column("config", sqlalchemy.JSON, nullable=True),
    sqlalchemy.Column("error", sqlalchemy.String, nullable=True),
    sqlalchemy.Column("pages_scraped", sqlalchemy.Integer, default=0),
    sqlalchemy.Column("created_at", sqlalchemy.DateTime, default=datetime.utcnow),
    sqlalchemy.Column("completed_at", sqlalchemy.DateTime, nullable=True),
)

# Scraped pages table
pages_table = sqlalchemy.Table(
    "scraped_pages",
    metadata,
    sqlalchemy.Column("id", sqlalchemy.Integer, primary_key=True, autoincrement=True),
    sqlalchemy.Column("job_id", sqlalchemy.String, nullable=False),
    sqlalchemy.Column("url", sqlalchemy.String, nullable=False),
    sqlalchemy.Column("title", sqlalchemy.String, nullable=True),
    sqlalchemy.Column("content_text", sqlalchemy.Text, nullable=True),
    sqlalchemy.Column("content_html", sqlalchemy.Text, nullable=True),
    sqlalchemy.Column("status_code", sqlalchemy.Integer, nullable=True),
    sqlalchemy.Column("content_type", sqlalchemy.String, nullable=True),
    sqlalchemy.Column("word_count", sqlalchemy.Integer, default=0),
    sqlalchemy.Column("scraped_at", sqlalchemy.DateTime, default=datetime.utcnow),
)

# Extracted data table
extracted_data_table = sqlalchemy.Table(
    "extracted_data",
    metadata,
    sqlalchemy.Column("id", sqlalchemy.Integer, primary_key=True, autoincrement=True),
    sqlalchemy.Column("job_id", sqlalchemy.String, nullable=False),
    sqlalchemy.Column("page_url", sqlalchemy.String, nullable=False),
    sqlalchemy.Column("field_name", sqlalchemy.String, nullable=False),
    sqlalchemy.Column("field_value", sqlalchemy.Text, nullable=True),
    sqlalchemy.Column("selector", sqlalchemy.String, nullable=True),
    sqlalchemy.Column("extraction_method", sqlalchemy.String, default="css"),
    sqlalchemy.Column("confidence", sqlalchemy.Float, nullable=True),
)

# Analysis results table
analysis_table = sqlalchemy.Table(
    "analysis_results",
    metadata,
    sqlalchemy.Column("id", sqlalchemy.Integer, primary_key=True, autoincrement=True),
    sqlalchemy.Column("job_id", sqlalchemy.String, nullable=False),
    sqlalchemy.Column("analysis_type", sqlalchemy.String, nullable=False),  # summary, ner, trend, sentiment
    sqlalchemy.Column("result_data", sqlalchemy.JSON, nullable=True),
    sqlalchemy.Column("created_at", sqlalchemy.DateTime, default=datetime.utcnow),
)

# Scheduled scrapes table
schedules_table = sqlalchemy.Table(
    "schedules",
    metadata,
    sqlalchemy.Column("id", sqlalchemy.Integer, primary_key=True, autoincrement=True),
    sqlalchemy.Column("user_id", sqlalchemy.Integer, nullable=True),
    sqlalchemy.Column("url", sqlalchemy.String, nullable=False),
    sqlalchemy.Column("cron_expression", sqlalchemy.String, nullable=False),
    sqlalchemy.Column("config", sqlalchemy.JSON, nullable=True),
    sqlalchemy.Column("enabled", sqlalchemy.Boolean, default=True),
    sqlalchemy.Column("last_run", sqlalchemy.DateTime, nullable=True),
    sqlalchemy.Column("next_run", sqlalchemy.DateTime, nullable=True),
    sqlalchemy.Column("created_at", sqlalchemy.DateTime, default=datetime.utcnow),
)

DB_PATH = "smartscrape.db"


async def get_db():
    """Get async database connection."""
    db = await aiosqlite.connect(DB_PATH)
    db.row_factory = aiosqlite.Row
    return db


async def init_db():
    """Initialize database tables."""
    db = await aiosqlite.connect(DB_PATH)
    try:
        await db.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT UNIQUE NOT NULL,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS scrape_jobs (
                id TEXT PRIMARY KEY,
                user_id INTEGER,
                url TEXT NOT NULL,
                job_type TEXT DEFAULT 'single',
                status TEXT DEFAULT 'pending',
                progress REAL DEFAULT 0.0,
                current_step TEXT,
                config JSON,
                error TEXT,
                pages_scraped INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                completed_at TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS scraped_pages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id TEXT NOT NULL,
                url TEXT NOT NULL,
                title TEXT,
                content_text TEXT,
                content_html TEXT,
                status_code INTEGER,
                content_type TEXT,
                word_count INTEGER DEFAULT 0,
                scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS extracted_data (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id TEXT NOT NULL,
                page_url TEXT NOT NULL,
                field_name TEXT NOT NULL,
                field_value TEXT,
                selector TEXT,
                extraction_method TEXT DEFAULT 'css',
                confidence REAL
            );

            CREATE TABLE IF NOT EXISTS analysis_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id TEXT NOT NULL,
                analysis_type TEXT NOT NULL,
                result_data JSON,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS schedules (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                url TEXT NOT NULL,
                cron_expression TEXT NOT NULL,
                config JSON,
                enabled BOOLEAN DEFAULT 1,
                last_run TIMESTAMP,
                next_run TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE INDEX IF NOT EXISTS idx_jobs_user ON scrape_jobs(user_id);
            CREATE INDEX IF NOT EXISTS idx_jobs_status ON scrape_jobs(status);
            CREATE INDEX IF NOT EXISTS idx_pages_job ON scraped_pages(job_id);
            CREATE INDEX IF NOT EXISTS idx_extracted_job ON extracted_data(job_id);
            CREATE INDEX IF NOT EXISTS idx_analysis_job ON analysis_results(job_id);
            CREATE INDEX IF NOT EXISTS idx_schedules_user ON schedules(user_id);
            """
        )
        await db.commit()
    finally:
        await db.close()
