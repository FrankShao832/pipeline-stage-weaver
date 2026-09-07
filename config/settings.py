"""StageWeaver configuration — Pydantic Settings.

Priority: SW_* env vars / .env file → defaults.
Reuses Asset Manager DB connection env vars (AM_DB_*) as fallback
so both tools can share the same database (ADR-001/002).

    from config.settings import get_settings
    settings = get_settings()
"""

from __future__ import annotations

import os
import sys
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Project root (repo top-level: where this package lives under config/)
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Default publish root. Priority: PUBLISH_ROOT env (injected by pipeline hatch)
# → platform dev-volume default. Note: SW_PUBLISH_ROOT (pydantic env prefix)
# still overrides this at Settings() instantiation.
_PUBLISH_ENV = os.getenv("PUBLISH_ROOT")
if _PUBLISH_ENV:
    _PUBLISH_DEFAULT = Path(_PUBLISH_ENV)
elif sys.platform == "darwin":
    _PUBLISH_DEFAULT = Path("/Volumes/Development/projects/y_pipeline_publish")
else:
    _PUBLISH_DEFAULT = Path("/srv/share/dev/projects/y_pipeline_publish")


class DatabaseSettings(BaseSettings):
    """PostgreSQL connection (single connection to asset_manager DB)."""

    model_config = SettingsConfigDict(env_prefix="SW_DB_", extra="ignore")

    host: str = "localhost"
    port: int = 5432
    name: str = "asset_manager"
    user: str = "frank"
    password: str = ""

    @property
    def url(self) -> str:
        """SQLAlchemy URL for the asset_manager database."""
        return (
            f"postgresql://{self.user}:{self.password}@{self.host}:{self.port}/{self.name}"
        )


class Settings(BaseSettings):
    """Top-level StageWeaver settings."""

    model_config = SettingsConfigDict(env_prefix="SW_", extra="ignore")

    # Database (SW_DB_* overrides; falls back to AM_DB_* via .env)
    db: DatabaseSettings = DatabaseSettings()

    # Publish root — where shot.usda output lands by default.
    publish_root: Path = _PUBLISH_DEFAULT

    # Simulated-data root — P4 experiment assets (gitignored).
    sim_root: Path = PROJECT_ROOT / "scripts" / "sim_output"

    # StageWeaver's own schema for write-side tables (assembly history / pins).
    db_schema: str = "stage_weaver"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the singleton settings instance."""
    return Settings()
