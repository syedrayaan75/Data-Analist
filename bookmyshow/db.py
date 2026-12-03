"""MySQL connection, cursor, transaction, and error-handling utilities."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

import mysql.connector
from mysql.connector import Error as MySQLError

from bookmyshow.config import DatabaseConfig


class DatabaseError(Exception):
    """Base exception for application-level database failures."""


class DatabaseConnectionError(DatabaseError):
    """Raised when connecting to the MySQL server or database fails."""


class QueryExecutionError(DatabaseError):
    """Raised when a SQL statement fails during execution."""


class RecordNotFoundError(DatabaseError):
    """Raised when an expected database record does not exist."""


class ConflictError(DatabaseError):
    """Raised when an operation violates uniqueness or seat-booking state."""


class DatabaseManager:
    """Manages MySQL connections, cursors, and atomic transactions."""

    def __init__(
        self,
        config: DatabaseConfig,
        connector: Callable[..., Any] | None = None,
    ) -> None:
        self.config = config
        self._connector = connector or mysql.connector.connect

    def _open_connection(self, include_database: bool = True) -> Any:
        try:
            return self._connector(
                **self.config.to_connect_kwargs(include_database=include_database)
            )
        except MySQLError as exc:
            target = (
                f"{self.config.host}:{self.config.port}/{self.config.database}"
                if include_database
                else f"{self.config.host}:{self.config.port}"
            )
            raise DatabaseConnectionError(
                f"Failed to connect to MySQL at {target}: {exc}"
            ) from exc

    @contextmanager
    def connection(self, include_database: bool = True) -> Iterator[Any]:
        """Yield an open MySQL connection and close it on exit."""
        conn = self._open_connection(include_database=include_database)
        try:
            yield conn
        finally:
            conn.close()

    @contextmanager
    def cursor(
        self,
        *,
        include_database: bool = True,
        dictionary: bool = False,
        buffered: bool = True,
        commit: bool = False,
    ) -> Iterator[Any]:
        """Yield a cursor and handle commit/rollback and cleanup."""
        with self.connection(include_database=include_database) as conn:
            cur = conn.cursor(dictionary=dictionary, buffered=buffered)
            try:
                yield cur
                if commit:
                    conn.commit()
            except MySQLError as exc:
                if commit:
                    conn.rollback()
                raise QueryExecutionError(f"MySQL query failed: {exc}") from exc
            except Exception:
                if commit:
                    conn.rollback()
                raise
            finally:
                cur.close()

    @contextmanager
    def transaction(
        self,
        *,
        dictionary: bool = False,
        buffered: bool = True,
    ) -> Iterator[Any]:
        """Yield a cursor inside an atomic database transaction."""
        with self.cursor(
            include_database=True,
            dictionary=dictionary,
            buffered=buffered,
            commit=True,
        ) as cur:
            yield cur

    def test_connection(self, include_database: bool = True) -> tuple[bool, str]:
        """Verify connectivity to MySQL and return ``(ok, detail_message)``."""
        try:
            with self.cursor(include_database=include_database) as cur:
                cur.execute("SELECT VERSION()")
                row = cur.fetchone()
                version = row[0] if row else "unknown"
            return True, f"Connected to MySQL {version}"
        except DatabaseError as exc:
            return False, str(exc)
