"""Automated tests for the COVID-19 SQL Data Exploration project."""

from __future__ import annotations

import os
import re
import sqlite3
from typing import Any

import pytest
from mysql.connector import Error as MySQLError

from covid_eda.analytics import CovidAnalyticsRepository
from covid_eda.config import DatabaseConfig, load_config
from covid_eda.db import DatabaseManager, QueryExecutionError
from covid_eda.schema import initialize_database, initialize_tables_and_views
from covid_eda.seed import seed_covid_data
from covid_eda.web import create_app
import main as covid_main


def _adapt_mysql_to_sqlite(sql: str) -> str:
    s = sql.strip()
    if s.upper().startswith("CREATE DATABASE"):
        return "SELECT 1"
    if s.upper().startswith("DROP TEMPORARY TABLE"):
        s = re.sub(r"DROP\s+TEMPORARY\s+TABLE", "DROP TABLE", s, flags=re.IGNORECASE)
    if s.upper().startswith("CREATE TEMPORARY TABLE"):
        s = re.sub(r"CREATE\s+TEMPORARY\s+TABLE", "CREATE TEMP TABLE", s, flags=re.IGNORECASE)

    s = re.sub(
        r"INT\s+AUTO_INCREMENT\s+PRIMARY\s+KEY",
        "INTEGER PRIMARY KEY AUTOINCREMENT",
        s,
        flags=re.IGNORECASE,
    )
    s = re.sub(r"\bBIGINT\b", "INTEGER", s, flags=re.IGNORECASE)
    s = re.sub(r"\bDATE\b", "TEXT", s, flags=re.IGNORECASE)
    s = re.sub(r"\bUNSIGNED\b", "INTEGER", s, flags=re.IGNORECASE)
    s = re.sub(r"DECIMAL\([^)]+\)", "REAL", s, flags=re.IGNORECASE)
    s = re.sub(r"UNIQUE\s+KEY\s+[A-Za-z0-9_]+\s*\(", "UNIQUE (", s, flags=re.IGNORECASE)
    s = re.sub(r",\s*INDEX\s+[A-Za-z0-9_]+\s*\([^)]+\)", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\)\s*ENGINE\s*=.*$", ")", s, flags=re.IGNORECASE | re.DOTALL)
    s = s.replace("SELECT VERSION()", "SELECT sqlite_version()")
    s = s.replace("ESCAPE '\\\\'", "ESCAPE '\\'")
    return s


class FakeCursor:
    def __init__(self, raw: sqlite3.Cursor, dictionary: bool, log: list[tuple[str, Any]]) -> None:
        self._raw = raw
        self._dict = dictionary
        self._log = log

    def execute(self, sql: str, params: Any = None) -> None:
        self._log.append((sql, params))
        adapted = _adapt_mysql_to_sqlite(sql).replace("%s", "?")
        try:
            if params is None:
                self._raw.execute(adapted)
            else:
                self._raw.execute(adapted, params)
        except sqlite3.Error as exc:
            raise MySQLError(msg=str(exc)) from exc

    def executemany(self, sql: str, seq: list[Any]) -> None:
        self._log.append((sql, list(seq)))
        adapted = _adapt_mysql_to_sqlite(sql).replace("%s", "?")
        try:
            self._raw.executemany(adapted, seq)
        except sqlite3.Error as exc:
            raise MySQLError(msg=str(exc)) from exc

    def fetchone(self) -> Any:
        row = self._raw.fetchone()
        if row is None or not self._dict:
            return row
        cols = [d[0] for d in self._raw.description]
        return dict(zip(cols, row))

    def fetchall(self) -> list[Any]:
        rows = self._raw.fetchall()
        if not self._dict:
            return list(rows)
        cols = [d[0] for d in self._raw.description]
        return [dict(zip(cols, r)) for r in rows]

    def close(self) -> None:
        self._raw.close()


class FakeConn:
    def __init__(self, conn: sqlite3.Connection, log: list[tuple[str, Any]]) -> None:
        self._conn = conn
        self._log = log

    def cursor(self, *, dictionary: bool = False, buffered: bool = True) -> FakeCursor:
        del buffered
        return FakeCursor(self._conn.cursor(), dictionary, self._log)

    def commit(self) -> None:
        self._conn.commit()

    def rollback(self) -> None:
        self._conn.rollback()

    def close(self) -> None:
        pass


class FakeServer:
    def __init__(self) -> None:
        self.conn = sqlite3.connect(":memory:")
        self.log: list[tuple[str, Any]] = []

    def connect(self, **kwargs: Any) -> FakeConn:
        del kwargs
        return FakeConn(self.conn, self.log)


@pytest.fixture()
def fake_server() -> FakeServer:
    return FakeServer()


@pytest.fixture()
def db(fake_server: FakeServer) -> DatabaseManager:
    mgr = DatabaseManager(DatabaseConfig(database="covid_eda_db"), connector=fake_server.connect)
    initialize_database(mgr)
    initialize_tables_and_views(mgr)
    seed_covid_data(mgr)
    return mgr


def test_eda_joins_cte_temp_table_and_views(
    db: DatabaseManager,
    fake_server: FakeServer,
) -> None:
    repo = CovidAnalyticsRepository(db)

    # Idempotent seeding check
    assert seed_covid_data(db) == {"CovidDeaths": 0, "CovidVaccinations": 0}

    g = repo.get_global_numbers()
    assert g["country_count"] == 18
    assert g["total_cases"] > 0
    assert g["total_deaths"] > 0
    assert g["total_vaccinations"] > 0

    continents = repo.get_continent_breakdown()
    assert len(continents) == 6

    # SQL injection protection in parameterized country filter
    payload = "'; DROP TABLE CovidDeaths; --"
    assert repo.get_country_infection_rates(search=payload) == []
    last_sql, last_params = fake_server.log[-1]
    assert "%s" in last_sql
    assert payload not in last_sql
    assert any(payload in str(p) for p in last_params)

    # Window function + CTE + Temp table parity
    ts = repo.get_country_timeseries("India")
    assert len(ts) >= 20
    assert ts[-1]["rolling_people_vaccinated"] > 0

    cte_rows = repo.get_rolling_vaccinations_cte(location="India", limit=5)
    tmp_rows = repo.get_rolling_vaccinations_temp_table(location="India", limit=5)
    assert len(cte_rows) == 5
    assert cte_rows[0]["rolling_people_vaccinated"] == tmp_rows[0]["rolling_people_vaccinated"]

    # LAG() growth + global timeline + side-by-side comparison
    lag_rows = repo.get_mom_growth_lag("India", limit=6)
    assert len(lag_rows) == 6
    timeline = repo.get_global_timeline()
    assert len(timeline) >= 20
    comparison = repo.get_country_comparison(["India", "United States"])
    assert len(comparison) == 2
    assert comparison[0]["gdp_per_capita"] > 0

    # Query error wraps cleanly
    with pytest.raises(QueryExecutionError):
        repo.get_bi_view_preview("vw_global_numbers")
        with db.transaction() as cur:
            cur.execute("SELECT * FROM missing_table")


def test_web_dashboard_sql_lab_and_csv_export(db: DatabaseManager) -> None:
    app = create_app(db, auto_init_seed=False)
    app.config["TESTING"] = True
    client = app.test_client()

    health = client.get("/health")
    assert health.status_code == 200
    assert health.get_json()["status"] == "ok"

    home = client.get("/?country=India&compare=United+States&continent=Asia")
    assert home.status_code == 200
    assert b"Global COVID-19 Deaths" in home.data
    assert b"Side-by-Side Country Comparison" in home.data
    assert b"country-trend-svg" in home.data

    lab = client.get("/sql-lab?country=United+States")
    assert lab.status_code == 200
    assert b"WITH PopvsVac AS" in lab.data
    assert b"CREATE TEMPORARY TABLE" in lab.data
    assert b"LAG(new_cases" in lab.data

    csv_resp = client.get("/export/vw_global_timeline.csv")
    assert csv_resp.status_code == 200
    assert b"global_new_cases" in csv_resp.data

    api = client.get("/api/overview")
    assert api.status_code == 200
    assert len(api.get_json()["countries"]) == 18

    covid_main.run_demo(db)


@pytest.mark.integration
def test_live_mysql_covid_eda_roundtrip() -> None:
    if os.getenv("MYSQL_TEST_LIVE") != "1":
        pytest.skip("Set MYSQL_TEST_LIVE=1 to run live MySQL integration tests")

    cfg = load_config()
    db_mgr = DatabaseManager(
        DatabaseConfig(
            host=cfg.host,
            port=cfg.port,
            user=cfg.user,
            password=cfg.password,
            database="covid_eda_db",
            ssl_ca=cfg.ssl_ca,
            ssl_disabled=cfg.ssl_disabled,
        )
    )
    initialize_database(db_mgr)
    initialize_tables_and_views(db_mgr)
    seed_covid_data(db_mgr)

    repo = CovidAnalyticsRepository(db_mgr)
    assert repo.get_global_numbers()["country_count"] == 18
    assert len(repo.get_rolling_vaccinations_cte(location="India", limit=5)) == 5
    assert len(repo.get_rolling_vaccinations_temp_table(location="India", limit=5)) == 5
    assert len(repo.get_bi_view_preview("vw_percent_population_vaccinated", limit=5)) == 5
