"""Automated unit, Flask web app, and live MySQL integration tests for BookMyShow."""

from __future__ import annotations

import os
import re
import sqlite3
from pathlib import Path
from typing import Any

import pytest
from mysql.connector import Error as MySQLError

from bookmyshow.cli import main, run_demo
from bookmyshow.config import DatabaseConfig, load_config
from bookmyshow.db import (
    ConflictError,
    DatabaseConnectionError,
    DatabaseManager,
    QueryExecutionError,
)
from bookmyshow.repository import BookMyShowRepository
from bookmyshow.schema import (
    describe_table,
    drop_tables,
    initialize_database,
    initialize_tables,
    validate_identifier,
)
from bookmyshow.seed import seed_sample_data
from bookmyshow.web import create_app
import run_app


def _adapt_mysql_sql_to_sqlite(sql: str) -> str:
    """Translate BookMyShow MySQL DDL/DML syntax to SQLite for offline tests."""
    normalized = sql.strip()
    if normalized.upper().startswith("CREATE DATABASE"):
        return "SELECT 1"
    if normalized.upper().startswith("DESCRIBE"):
        match = re.search(r"`([A-Za-z_][A-Za-z0-9_]*)`", normalized)
        table = match.group(1) if match else "movies"
        return f"PRAGMA table_info({table})"

    normalized = re.sub(
        r"INT\s+AUTO_INCREMENT\s+PRIMARY\s+KEY",
        "INTEGER PRIMARY KEY AUTOINCREMENT",
        normalized,
        flags=re.IGNORECASE,
    )
    normalized = re.sub(r"\bYEAR\b", "INTEGER", normalized)
    normalized = re.sub(r"\bDATETIME\b", "TEXT", normalized)
    normalized = re.sub(
        r"ON\s+UPDATE\s+CURRENT_TIMESTAMP", "", normalized, flags=re.IGNORECASE
    )
    normalized = re.sub(
        r"UNIQUE\s+KEY\s+[A-Za-z0-9_]+\s*\(",
        "UNIQUE (",
        normalized,
        flags=re.IGNORECASE,
    )
    normalized = re.sub(
        r"\)\s*ENGINE\s*=.*$",
        ")",
        normalized,
        flags=re.IGNORECASE | re.DOTALL,
    )
    normalized = normalized.replace("SELECT VERSION()", "SELECT sqlite_version()")
    normalized = normalized.replace("ESCAPE '\\\\'", "ESCAPE '\\'")
    normalized = re.sub(
        r"ON\s+DUPLICATE\s+KEY\s+UPDATE\s+rating\s*=\s*%s,\s*comment\s*=\s*%s",
        "ON CONFLICT(movie_id, user_id) DO UPDATE SET rating = excluded.rating, comment = excluded.comment",
        normalized,
        flags=re.IGNORECASE,
    )
    return normalized


class FakeMySQLCursor:
    def __init__(
        self,
        raw_cursor: sqlite3.Cursor,
        *,
        dictionary: bool,
        executed_log: list[tuple[str, Any]],
    ) -> None:
        self._raw = raw_cursor
        self._dictionary = dictionary
        self._executed_log = executed_log

    @property
    def lastrowid(self) -> int:
        return int(self._raw.lastrowid or 0)

    @property
    def rowcount(self) -> int:
        return int(self._raw.rowcount)

    def _prepare(self, sql: str, params: Any) -> tuple[str, Any]:
        self._executed_log.append((sql, params))
        adapted = _adapt_mysql_sql_to_sqlite(sql)
        if "ON CONFLICT(movie_id, user_id)" in adapted and params is not None:
            params = tuple(params[:4])
        adapted = adapted.replace("%s", "?")
        return adapted, params

    def execute(self, sql: str, params: Any = None) -> None:
        adapted, prepared_params = self._prepare(sql, params)
        try:
            if prepared_params is None:
                self._raw.execute(adapted)
            else:
                self._raw.execute(adapted, prepared_params)
        except sqlite3.Error as exc:
            raise MySQLError(msg=str(exc)) from exc

    def executemany(self, sql: str, seq_of_params: list[Any]) -> None:
        self._executed_log.append((sql, list(seq_of_params)))
        adapted = _adapt_mysql_sql_to_sqlite(sql).replace("%s", "?")
        try:
            self._raw.executemany(adapted, seq_of_params)
        except sqlite3.Error as exc:
            raise MySQLError(msg=str(exc)) from exc

    def _convert_row(self, row: tuple[Any, ...] | None) -> Any:
        if row is None or not self._dictionary:
            return row
        columns = [desc[0] for desc in self._raw.description]
        return dict(zip(columns, row))

    def fetchone(self) -> Any:
        return self._convert_row(self._raw.fetchone())

    def fetchall(self) -> list[Any]:
        rows = self._raw.fetchall()
        if not self._dictionary:
            return list(rows)
        columns = [desc[0] for desc in self._raw.description]
        return [dict(zip(columns, r)) for r in rows]

    def close(self) -> None:
        self._raw.close()


class FakeMySQLConnection:
    def __init__(
        self,
        sqlite_conn: sqlite3.Connection,
        executed_log: list[tuple[str, Any]],
        stats: dict[str, int],
    ) -> None:
        self._conn = sqlite_conn
        self._executed_log = executed_log
        self._stats = stats

    def cursor(self, *, dictionary: bool = False, buffered: bool = True) -> FakeMySQLCursor:
        del buffered
        return FakeMySQLCursor(
            self._conn.cursor(),
            dictionary=dictionary,
            executed_log=self._executed_log,
        )

    def commit(self) -> None:
        self._stats["commits"] += 1
        self._conn.commit()

    def rollback(self) -> None:
        self._stats["rollbacks"] += 1
        self._conn.rollback()

    def close(self) -> None:
        self._stats["closes"] += 1


class FakeMySQLServer:
    def __init__(self) -> None:
        self.sqlite_conn = sqlite3.connect(":memory:")
        self.sqlite_conn.execute("PRAGMA foreign_keys = ON")
        self.executed_log: list[tuple[str, Any]] = []
        self.stats = {"commits": 0, "rollbacks": 0, "closes": 0}

    def connect(self, **kwargs: Any) -> FakeMySQLConnection:
        del kwargs
        return FakeMySQLConnection(self.sqlite_conn, self.executed_log, self.stats)


@pytest.fixture()
def fake_server() -> FakeMySQLServer:
    return FakeMySQLServer()


@pytest.fixture()
def db(fake_server: FakeMySQLServer) -> DatabaseManager:
    cfg = DatabaseConfig(database="bookmyshow_db")
    manager = DatabaseManager(cfg, connector=fake_server.connect)
    initialize_database(manager)
    initialize_tables(manager)
    return manager


@pytest.fixture()
def repo(db: DatabaseManager) -> BookMyShowRepository:
    return BookMyShowRepository(db)


def test_load_config_and_env_isolation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for var in ("MYSQL_HOST", "MYSQL_PORT", "MYSQL_USER", "MYSQL_PASSWORD", "MYSQL_DATABASE"):
        monkeypatch.delenv(var, raising=False)

    env_file = tmp_path / ".env"
    env_file.write_text(
        "MYSQL_HOST=127.0.0.1\n"
        "MYSQL_PORT=3306\n"
        "MYSQL_USER=bms_user\n"
        "MYSQL_PASSWORD=secret\n"
        "MYSQL_DATABASE=bookmyshow_test\n",
        encoding="utf-8",
    )
    cfg = load_config(env_file)
    assert cfg.user == "bms_user"
    assert cfg.database == "bookmyshow_test"
    assert "MYSQL_DATABASE" not in os.environ


def test_load_config_mysql_url_and_ssl_pem(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MYSQL_URL", "mysql://cloud_user:p%40ss@db.cloud.io:25060/defaultdb")
    monkeypatch.setenv("MYSQL_SSL_CA_PEM", "-----BEGIN CERTIFICATE-----\\nABC\\n-----END CERTIFICATE-----")
    cfg = load_config()
    assert cfg.host == "db.cloud.io"
    assert cfg.port == 25060
    assert cfg.user == "cloud_user"
    assert cfg.password == "p@ss"
    assert cfg.database == "defaultdb"
    assert cfg.ssl_ca != ""
    assert Path(cfg.ssl_ca).exists()
    kwargs = cfg.to_connect_kwargs(include_database=True)
    assert kwargs["ssl_verify_cert"] is True


def test_connection_and_query_error_handling(
    db: DatabaseManager,
    fake_server: FakeMySQLServer,
) -> None:
    def failing(**kwargs: Any) -> Any:
        del kwargs
        raise MySQLError(msg="Connection refused")

    bad_db = DatabaseManager(DatabaseConfig(), connector=failing)
    with pytest.raises(DatabaseConnectionError, match="Connection refused"):
        with bad_db.connection():
            pass

    rollbacks_before = fake_server.stats["rollbacks"]
    with pytest.raises(QueryExecutionError):
        with db.transaction() as cur:
            cur.execute("SELECT * FROM does_not_exist")
    assert fake_server.stats["rollbacks"] == rollbacks_before + 1


def test_schema_ddl_and_identifier_validation(db: DatabaseManager) -> None:
    assert validate_identifier("bookmyshow_db") == "bookmyshow_db"
    with pytest.raises(ValueError):
        validate_identifier("bad; DROP TABLE movies")

    cols = describe_table(db, "bookings")
    col_names = {c[1] for c in cols}
    assert {"id", "booking_code", "user_id", "show_id", "total_amount", "status"} <= col_names

    drop_tables(db)
    with pytest.raises(QueryExecutionError):
        BookMyShowRepository(db).list_cities()


def test_seed_and_sql_injection_protection(
    repo: BookMyShowRepository,
    fake_server: FakeMySQLServer,
) -> None:
    counts = seed_sample_data(repo)
    assert counts["cities"] == 5
    assert counts["theaters"] == 7
    assert counts["movies"] == 8
    assert counts["bookings"] == 4
    # Idempotent second run
    assert seed_sample_data(repo)["movies"] == 0

    payload = "'; DROP TABLE bookings; --"
    assert repo.list_movies(search=payload) == []
    search_sql, search_params = fake_server.executed_log[-1]
    assert "%s" in search_sql
    assert payload not in search_sql
    assert any(payload in str(p) for p in search_params)


def test_atomic_booking_double_booking_conflict_and_cancellation(
    repo: BookMyShowRepository,
) -> None:
    seed_sample_data(repo)
    movie = repo.list_movies(search="Inception")[0]
    show = repo.list_shows_for_movie(movie.id)[0]
    _, seats = repo.get_seat_map(show.id)
    free_seats = [s for s in seats if not s.is_booked]
    chosen = [free_seats[0].id, free_seats[1].id]

    user = repo.get_or_create_user("Test User", "test@bms.local", "+91-9999999999")
    booking = repo.create_booking(
        user_id=user.id,
        show_id=show.id,
        seat_ids=chosen,
        payment_method="UPI",
    )
    assert booking.status == "CONFIRMED"
    assert booking.payment_status == "SUCCESS"
    assert booking.total_amount > booking.subtotal

    # Double-booking any of those seats must raise ConflictError
    with pytest.raises(ConflictError, match="already been booked"):
        repo.create_booking(
            user_id=user.id,
            show_id=show.id,
            seat_ids=[chosen[0]],
            payment_method="CARD",
        )

    # Cancelling refunds payment and frees up the seats immediately
    cancelled = repo.cancel_booking(booking.id)
    assert cancelled.status == "CANCELLED"
    assert cancelled.payment_status == "REFUNDED"

    rebooked = repo.create_booking(
        user_id=user.id,
        show_id=show.id,
        seat_ids=[chosen[0]],
        payment_method="WALLET",
    )
    assert rebooked.status == "CONFIRMED"


def test_addons_gst_promo_and_masked_payment(
    repo: BookMyShowRepository,
) -> None:
    seed_sample_data(repo)
    movie = repo.list_movies(search="Inception")[0]
    show = repo.list_shows_for_movie(movie.id)[0]
    _, seats = repo.get_seat_map(show.id)
    free_seats = [s for s in seats if not s.is_booked]
    chosen = [free_seats[0].id, free_seats[1].id]

    user = repo.get_or_create_user("Combo Buyer", "combo@bms.local", "+91-9888877777")
    booking = repo.create_booking(
        user_id=user.id,
        show_id=show.id,
        seat_ids=chosen,
        payment_method="CARD",
        payment_details="Card (•••• 4242)",
        addons={"popcorn_pepsi": 2},
        promo_code="BMSFIRST",
    )
    assert booking.addons_total == 580.0
    assert "2x Large Salted Popcorn + Pepsi Combo" in booking.addons_summary
    assert booking.gst_amount == round(booking.convenience_fee * 0.18, 2)
    assert booking.promo_code == "BMSFIRST"
    assert booking.discount_amount == 150.0
    assert booking.payment_details == "Card (•••• 4242)"
    expected_total = round(
        booking.subtotal
        + booking.addons_total
        + booking.convenience_fee
        + booking.gst_amount
        - booking.discount_amount,
        2,
    )
    assert booking.total_amount == expected_total

    with pytest.raises(ValueError, match="Invalid or expired promo code"):
        repo.validate_promo_code("NOPE999", 500.0)
    with pytest.raises(ValueError, match="minimum order"):
        repo.validate_promo_code("WEEKEND100", 300.0)


def test_flask_web_app_full_user_journey(db: DatabaseManager) -> None:
    app = create_app(db, auto_init_seed=True)
    app.config["TESTING"] = True
    client = app.test_client()

    # Home, health check & filtered search
    health = client.get("/health")
    assert health.status_code == 200
    assert health.get_json()["status"] == "ok"

    resp = client.get("/")
    assert resp.status_code == 200
    assert b"book" in resp.data and b"Inception" in resp.data
    assert b"/static/posters/inception.jpg" in resp.data

    # Movie detail & review submission
    repo: BookMyShowRepository = app.extensions["repo"]
    movie = repo.list_movies(search="Inception")[0]
    detail_resp = client.get(f"/movies/{movie.id}")
    assert detail_resp.status_code == 200
    assert b"/static/posters/inception.jpg" in detail_resp.data

    rev_resp = client.post(
        f"/movies/{movie.id}/review",
        data={
            "full_name": "Web Reviewer",
            "email": "web@bms.local",
            "rating": "9.5",
            "comment": "Awesome IMAX show!",
        },
        follow_redirects=True,
    )
    assert rev_resp.status_code == 200
    assert b"Awesome IMAX show!" in rev_resp.data

    # Seat map, promo API & HTML checkout with card masking
    show = repo.list_shows_for_movie(movie.id)[0]
    seat_page = client.get(f"/shows/{show.id}/seats")
    assert seat_page.status_code == 200
    assert b"Auto-Pick Best Seats" in seat_page.data
    assert b"Grab a Bite!" in seat_page.data
    assert b"BMSFIRST" in seat_page.data

    promo_ok = client.post(
        "/api/promo/validate",
        json={"code": "BMSFIRST", "eligible_amount": 500},
    )
    assert promo_ok.status_code == 200
    assert promo_ok.get_json()["discount"] == 100.0

    seats_json = client.get(f"/api/shows/{show.id}/seats").get_json()
    free_ids = [s["id"] for s in seats_json["seats"] if not s["is_booked"]][:2]

    api_resp = client.post(
        "/api/bookings",
        json={
            "full_name": "API Buyer",
            "email": "api@bms.local",
            "phone": "+91-8888888888",
            "show_id": show.id,
            "seat_ids": free_ids,
            "payment_method": "CARD",
            "payment_details": "Card (•••• 4242)",
            "addons": {"nachos_dip": 1},
            "promo_code": "BMSFIRST",
        },
    )
    assert api_resp.status_code == 201
    booking_code = api_resp.get_json()["booking_code"]
    booking_id = api_resp.get_json()["id"]

    # Double-booking via API returns 409 Conflict
    dup_resp = client.post(
        "/api/bookings",
        json={
            "full_name": "API Buyer 2",
            "email": "api2@bms.local",
            "phone": "+91-7777777777",
            "show_id": show.id,
            "seat_ids": [free_ids[0]],
            "payment_method": "UPI",
        },
    )
    assert dup_resp.status_code == 409

    # Ticket page with QR SVG & itemized bill, bookings list, cancel & admin dashboard
    ticket_page = client.get(f"/bookings/{booking_code}")
    assert ticket_page.status_code == 200
    assert b"Ticket QR Code" in ticket_page.data
    assert b"Crispy Nachos" in ticket_page.data
    assert b"Integrated GST" in ticket_page.data
    assert client.get("/bookings").status_code == 200
    cancel_resp = client.post(f"/bookings/{booking_id}/cancel", follow_redirects=True)
    assert b"REFUNDED" in cancel_resp.data
    assert client.get("/admin").status_code == 200


def test_demo_and_cli_help(
    db: DatabaseManager,
    repo: BookMyShowRepository,
    capsys: pytest.CaptureFixture[str],
) -> None:
    run_demo(db, repo)
    out = capsys.readouterr().out
    assert "BookMyShow Replica (Python + MySQL) Demo" in out
    assert "CONFLICT GUARD" in out

    with pytest.raises(SystemExit) as exc_info:
        main(["--help"])
    assert exc_info.value.code == 0

    with pytest.raises(SystemExit) as run_exc:
        run_app.main(["--help"])
    assert run_exc.value.code == 0


def test_run_app_launcher_opens_browser(
    db: DatabaseManager,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    opened_urls: list[str] = []
    started_server: list[tuple[str, int]] = []

    class FakeTimer:
        def __init__(self, interval: float, fn: Any, args: tuple[Any, ...]) -> None:
            del interval
            self._fn = fn
            self._args = args
            self.daemon = False

        def start(self) -> None:
            self._fn(*self._args)

    app = create_app(db, auto_init_seed=True)
    monkeypatch.setattr(run_app, "load_config", lambda: db.config)
    monkeypatch.setattr(run_app, "DatabaseManager", lambda cfg: db)
    monkeypatch.setattr(run_app, "create_app", lambda *a, **kw: app)
    monkeypatch.setattr(run_app.threading, "Timer", FakeTimer)
    monkeypatch.setattr(run_app.webbrowser, "open", lambda url: opened_urls.append(url))
    monkeypatch.setattr(
        app,
        "run",
        lambda host="127.0.0.1", port=5000, debug=False: started_server.append((host, port)),
    )

    rc = run_app.main(["--port", "5051"])
    assert rc == 0
    assert opened_urls == ["http://127.0.0.1:5051/"]
    assert started_server == [("127.0.0.1", 5051)]


@pytest.mark.integration
def test_live_mysql_bookmyshow_roundtrip() -> None:
    if os.getenv("MYSQL_TEST_LIVE") != "1":
        pytest.skip("Set MYSQL_TEST_LIVE=1 to run live MySQL integration tests")

    cfg = load_config()
    db_mgr = DatabaseManager(cfg)
    initialize_database(db_mgr)
    initialize_tables(db_mgr)
    repo = BookMyShowRepository(db_mgr)
    seed_sample_data(repo)

    movies = repo.list_movies(search="Inception")
    assert movies
    show = repo.list_shows_for_movie(movies[0].id)[0]
    _, seats = repo.get_seat_map(show.id)
    free = [s for s in seats if not s.is_booked]
    assert free

    user = repo.get_or_create_user("Live Tester", "live@bms.test", "+91-9000012345")
    booking = repo.create_booking(
        user_id=user.id,
        show_id=show.id,
        seat_ids=[free[0].id],
        payment_method="UPI",
    )
    try:
        assert booking.status == "CONFIRMED"
        cancelled = repo.cancel_booking(booking.id)
        assert cancelled.status == "CANCELLED"
        assert cancelled.payment_status == "REFUNDED"
    finally:
        if repo.get_booking(booking_id=booking.id) and repo.get_booking(booking_id=booking.id).status == "CONFIRMED":  # type: ignore[union-attr]
            repo.cancel_booking(booking.id)
