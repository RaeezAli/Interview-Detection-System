"""Read and validate runtime configuration without initializing ML models."""
from __future__ import annotations

import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_config(overrides: dict | None = None) -> dict:
    load_dotenv(PROJECT_ROOT / ".env", override=False)
    env = os.getenv("APP_ENV", "development").strip().lower()
    if overrides and "APP_ENV" in overrides:
        env = overrides["APP_ENV"]
    if env not in {"development", "testing", "production"}:
        raise ValueError("APP_ENV must be development, testing or production")
    try:
        max_mb = int(os.getenv("MAX_UPLOAD_SIZE_MB", "100"))
    except ValueError as exc:
        raise ValueError("MAX_UPLOAD_SIZE_MB must be a positive integer") from exc
    if max_mb <= 0:
        raise ValueError("MAX_UPLOAD_SIZE_MB must be a positive integer")
    def positive_setting(name, default):
        value = int(os.getenv(name, str(default)))
        if value <= 0:
            raise ValueError(f"{name} must be positive")
        return value

    config = {
        "APP_ENV": env,
        "SECRET_KEY": os.getenv("SECRET_KEY") or None,
        "MAX_CONTENT_LENGTH": max_mb * 1024 * 1024,
        "MAX_VIDEO_SECONDS": positive_setting("MAX_VIDEO_SECONDS", 900),
        "MAX_RECORDING_SECONDS": positive_setting("MAX_RECORDING_SECONDS", 300),
        "UPLOAD_RETENTION_HOURS": positive_setting("UPLOAD_RETENTION_HOURS", 24),
        "ANALYSIS_SAMPLE_HZ": min(5, positive_setting("ANALYSIS_SAMPLE_HZ", 2)),
        "ANALYSIS_TIMEOUT_SECONDS": positive_setting("ANALYSIS_TIMEOUT_SECONDS", 600),
        "WHISPER_MODEL_DIR": str(PROJECT_ROOT / os.getenv("WHISPER_MODEL_DIR", "models/whisper-base")),
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "SESSION_COOKIE_SECURE": env == "production",
        "TESTING": env == "testing",
        "DEBUG": False,
    }
    config.update(overrides or {})
    if env == "production" and not config["SECRET_KEY"]:
        raise ValueError("SECRET_KEY is required in production")
    if not config["SECRET_KEY"]:
        config["SECRET_KEY"] = secrets.token_hex(32)
    return config
