"""Test-only settings: no local .env or external services are required."""

import os

os.environ.update(
    APP_NAME="Booking tests",
    DEBUG="false",
    DATABASE_URL="sqlite+aiosqlite:///:memory:",
    JWT_SECRET_KEY="test-only-secret-key-never-use-in-production",
    APP_TIMEZONE="Asia/Shanghai",
    LLM_BASE_URL="http://unused.test/v1",
    LLM_MODEL="test-model",
    LLM_API_KEY="test-only-unused-api-key",
)
