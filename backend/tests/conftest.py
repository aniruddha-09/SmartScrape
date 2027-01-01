"""Pytest configuration."""

import os
import pytest

# Use in-memory SQLite for tests
os.environ["SMARTSCRAPE_DATABASE_URL"] = "sqlite+aiosqlite://"
os.environ["SMARTSCRAPE_SECRET_KEY"] = "test-secret-key-for-testing-only"
os.environ["SMARTSCRAPE_REDIS_URL"] = ""
