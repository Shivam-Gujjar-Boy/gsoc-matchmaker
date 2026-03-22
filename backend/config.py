"""
Configuration management for GSoC Matchmaker.
"""
import os
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Application settings from environment variables."""

    # Database
    DATABASE_URL: str = "postgresql://gsoc_user:gsoc_password@localhost/gsoc"

    # Redis
    REDIS_URL: str = "redis://localhost:6379"

    # API Keys
    GITHUB_TOKEN: Optional[str] = None
    OPENAI_API_KEY: Optional[str] = None

    # ML Models
    OPENAI_MODEL: str = "gpt-4o-mini"
    SENTENCE_TRANSFORMER_MODEL: str = "all-MiniLM-L6-v2"

    # Caching
    CRAWL_INTERVAL_HOURS: int = 6
    QUERY_CACHE_TTL_SECONDS: int = 3600  # 1 hour
    PROJECT_CACHE_TTL_SECONDS: int = 86400  # 24 hours
    DISCOVERY_CACHE_TTL_SECONDS: int = 21600  # 6 hours

    # Rate limiting
    REQUESTS_PER_SECOND: int = 1
    MAX_RETRIES: int = 3

    # Performance
    DISCOVERY_BATCH_SIZE: int = 20
    MATCHING_TOP_K: int = 100
    MATCHING_RETURN_K: int = 20

    # Logging
    LOG_LEVEL: str = "INFO"

    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    WORKERS: int = 4

    class Config:
        env_file = ".env"


settings = Settings()
