"""Configuration management for local and cloud MySQL connections."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import tempfile
from typing import Any
from urllib.parse import unquote, urlparse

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
    ssl_ca: str = ""
    ssl_disabled: bool = False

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
        if self.ssl_disabled:
            kwargs["ssl_disabled"] = True
        elif self.ssl_ca:
            kwargs["ssl_ca"] = self.ssl_ca
            kwargs["ssl_verify_cert"] = True
        return kwargs


def _materialize_ca_pem(pem_text: str) -> str:
    """Write an inline CA PEM string to a deterministic temp file path."""
    cleaned = pem_text.replace("\\n", "\n").strip() + "\n"
    digest = hashlib.sha256(cleaned.encode("utf-8")).hexdigest()[:12]
    ca_path = Path(tempfile.gettempdir()) / f"bookmyshow_mysql_ca_{digest}.pem"
    if not ca_path.exists():
        ca_path.write_text(cleaned, encoding="utf-8")
    return str(ca_path)


def load_config(env_file: str | Path | None = None) -> DatabaseConfig:
    """Load MySQL configuration from env vars, optional URL, and optional ``.env`` file."""
    if env_file is not None:
        file_values = dotenv_values(dotenv_path=Path(env_file))
    else:
        discovered = find_dotenv(usecwd=True)
        file_values = dotenv_values(dotenv_path=discovered) if discovered else {}

    def _get(key: str, default: str = "") -> str:
        if key in os.environ:
            return os.environ[key]
        val = file_values.get(key)
        return val if val is not None else default

    raw_url = _get("MYSQL_URL") or _get("DATABASE_URL")
    url_from_env = "MYSQL_URL" in os.environ or "DATABASE_URL" in os.environ
    url_host = url_user = url_password = url_db = ""
    url_port = ""
    if raw_url.strip():
        parsed = urlparse(raw_url.strip())
        if parsed.scheme.startswith("mysql"):
            url_host = parsed.hostname or ""
            url_port = str(parsed.port) if parsed.port else ""
            url_user = unquote(parsed.username) if parsed.username else ""
            url_password = unquote(parsed.password) if parsed.password else ""
            url_db = parsed.path.lstrip("/")

    def _resolve(key: str, url_val: str, default: str = "") -> str:
        if key in os.environ:
            return os.environ[key]
        if url_from_env and url_val:
            return url_val
        file_val = file_values.get(key)
        if file_val is not None:
            return file_val
        if url_val:
            return url_val
        return default

    port_raw = (_resolve("MYSQL_PORT", url_port, "3306")).strip()
    try:
        port = int(port_raw)
    except ValueError as exc:
        raise ValueError(f"Invalid MYSQL_PORT value: {port_raw!r}") from exc

    timeout_raw = (_get("MYSQL_CONNECT_TIMEOUT") or "10").strip()
    try:
        timeout = int(timeout_raw)
    except ValueError as exc:
        raise ValueError(f"Invalid MYSQL_CONNECT_TIMEOUT value: {timeout_raw!r}") from exc

    ssl_ca = _get("MYSQL_SSL_CA").strip()
    ssl_ca_pem = _get("MYSQL_SSL_CA_PEM").strip()
    if not ssl_ca and ssl_ca_pem:
        ssl_ca = _materialize_ca_pem(ssl_ca_pem)

    ssl_disabled = _get("MYSQL_SSL_DISABLED").strip().lower() in {"1", "true", "yes"}

    return DatabaseConfig(
        host=(_resolve("MYSQL_HOST", url_host, "127.0.0.1")).strip() or "127.0.0.1",
        port=port,
        user=(_resolve("MYSQL_USER", url_user, "root")).strip() or "root",
        password=_resolve("MYSQL_PASSWORD", url_password, ""),
        database=(_resolve("MYSQL_DATABASE", url_db, "bookmyshow_db")).strip()
        or "bookmyshow_db",
        connection_timeout=timeout,
        ssl_ca=ssl_ca,
        ssl_disabled=ssl_disabled,
    )
