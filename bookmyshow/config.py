"""Configuration management for MySQL connections."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dotenv import dotenv_values, find_dotenv


@dataclass(frozen=True)
class DatabaseConfig:
    """Connection parameters for a MySQL server and target database."""

    host: str = "127.0.0.1"
    port: int = 3306
    user: str = "root"
    password: str = ""
    database: str = "bookmyshow_db"
    connection_timeout: int = 10

    def to_connect_kwargs(self, include_database: bool = True) -> dict[str, Any]:
        """Return keyword arguments suitable for ``mysql.connector.connect``."""
        kwargs: dict[str, Any] = {
            "host": self.host,
            "port": self.port,
            "user": self.user,
            "password": self.password,
            "connection_timeout": self.connection_timeout,
            "autocommit": False,
        }
        if include_database and self.database:
            kwargs["database"] = self.database
        return kwargs


def load_config(env_file: str | Path | None = None) -> DatabaseConfig:
    """Load MySQL configuration from environment variables and an optional ``.env`` file."""
    if env_file is not None:
        file_values = dotenv_values(dotenv_path=Path(env_file))
    else:
        discovered = find_dotenv(usecwd=True)
        file_values = dotenv_values(dotenv_path=discovered) if discovered else {}

    def _get(key: str, default: str) -> str:
        if key in os.environ:
            return os.environ[key]
        val = file_values.get(key)
        return val if val is not None else default

    port_raw = _get("MYSQL_PORT", "3306").strip()
    try:
        port = int(port_raw)
    except ValueError as exc:
        raise ValueError(f"Invalid MYSQL_PORT value: {port_raw!r}") from exc

    timeout_raw = _get("MYSQL_CONNECT_TIMEOUT", "10").strip()
    try:
        timeout = int(timeout_raw)
    except ValueError as exc:
        raise ValueError(f"Invalid MYSQL_CONNECT_TIMEOUT value: {timeout_raw!r}") from exc

    return DatabaseConfig(
        host=_get("MYSQL_HOST", "127.0.0.1").strip() or "127.0.0.1",
        port=port,
        user=_get("MYSQL_USER", "root").strip() or "root",
        password=_get("MYSQL_PASSWORD", ""),
        database=_get("MYSQL_DATABASE", "bookmyshow_db").strip() or "bookmyshow_db",
        connection_timeout=timeout,
    )
