"""Settings from environment variables. Production refuses to start half-configured."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache


class ConfigError(RuntimeError):
    pass


@dataclass(frozen=True)
class Settings:
    development: bool
    database_url: str
    hosts: tuple[str, ...]
    privacy_contact: str
    timezone: str

    @property
    def cookie_name(self) -> str:
        # The __Host- prefix makes browsers reject the cookie unless it is Secure, host-only and Path=/.
        return "khanya_session" if self.development else "__Host-khanya_session"


def load() -> Settings:
    development = os.getenv("KHANYA_ENV", "production").strip().lower() == "development"
    database_url = os.getenv("KHANYA_DATABASE_URL", "").strip()
    hosts = tuple(h.strip().lower() for h in os.getenv("KHANYA_HOSTS", "").split(",") if h.strip())
    if development:
        database_url = database_url or "sqlite:///khanya-dev.db"
        hosts = hosts or ("localhost", "127.0.0.1")
    if not database_url:
        raise ConfigError("Set KHANYA_DATABASE_URL, or KHANYA_ENV=development for a local SQLite file.")
    if not hosts or "*" in hosts:
        raise ConfigError("Set KHANYA_HOSTS to the exact host names this site answers to, for example learn.example.co.za.")
    if database_url.startswith(("postgres://", "postgresql://")):  # hosts hand out these forms; name the driver
        database_url = "postgresql+psycopg://" + database_url.split("://", 1)[1]
    return Settings(
        development=development,
        database_url=database_url,
        hosts=hosts,
        privacy_contact=os.getenv("KHANYA_PRIVACY_CONTACT", "").strip(),
        timezone=os.getenv("KHANYA_TIMEZONE", "Africa/Johannesburg").strip(),
    )


@lru_cache
def settings() -> Settings:
    return load()
