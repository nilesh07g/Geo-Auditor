"""Configuration settings for GEO Auditor API."""

import os
from typing import List
from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv()

DEFAULT_CORS_ORIGINS = [
    "https://geo-auditor-frontend.vercel.app",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]


def get_cors_origins() -> List[str]:
    configured_origins = os.getenv("CORS_ORIGINS")
    if not configured_origins:
        return DEFAULT_CORS_ORIGINS.copy()
    return [
        origin.strip().rstrip("/")
        for origin in configured_origins.split(",")
        if origin.strip()
    ]


class Settings(BaseModel):
    PROJECT_NAME: str = "GEO Auditor API"
    VERSION: str = "0.1.0"
    API_PREFIX: str = "/api"

    # HTTP Fetcher Settings
    HTTP_TIMEOUT: float = 15.0  # seconds per page fetch
    MAX_CONTENT_PAGES: int = 3  # homepage + about + 1 service page
    # Modern browser User-Agent to pass Cloudflare/WAF checks on SMB and SaaS marketing sites
    USER_AGENT: str = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36 "
        "GEOAuditor/1.0"
    )

    # CORS Allowed Origins
    CORS_ORIGINS: List[str] = get_cors_origins()

    # LLM Settings (Optional for experimental probe)
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")

    # PostgreSQL Settings
    DATABASE_URL: str = os.getenv("DATABASE_URL", "")
    MIGRATION_DATABASE_URL: str = os.getenv("MIGRATION_DATABASE_URL", "")
    DATABASE_POOL_SIZE: int = int(os.getenv("DATABASE_POOL_SIZE", "1"))
    DATABASE_MAX_OVERFLOW: int = int(os.getenv("DATABASE_MAX_OVERFLOW", "0"))

    # Supabase Auth JWT verification
    SUPABASE_URL: str = os.getenv("SUPABASE_URL", "").rstrip("/")
    SUPABASE_JWT_ALGORITHM: str = os.getenv("SUPABASE_JWT_ALGORITHM", "ES256").upper()
    SUPABASE_JWT_AUDIENCE: str = os.getenv("SUPABASE_JWT_AUDIENCE", "authenticated")
    AUDIT_RETRY_SECRET: str = os.getenv("AUDIT_RETRY_SECRET", "")


settings = Settings()
