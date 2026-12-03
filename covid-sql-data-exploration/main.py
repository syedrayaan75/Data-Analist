"""CLI & one-step launcher for the COVID-19 SQL Data Exploration project."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
import sys
import threading
import webbrowser

from covid_eda.analytics import CovidAnalyticsRepository
from covid_eda.config import load_config
from covid_eda.db import DatabaseError, DatabaseManager
from covid_eda.schema import initialize_database, initialize_tables_and_views
from covid_eda.seed import seed_covid_data
from covid_eda.web import create_app


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="COVID-19 SQL Data Exploration (Python + MySQL + BI Dashboard)",
    )
    parser.add_argument("--check", action="store_true", help="Verify MySQL connection")
    parser.add_argument("--init", action="store_true", help="Create schema, tables & views")
    parser.add_argument("--seed", action="store_true", help="Seed CovidDeaths & CovidVaccinations")
    parser.add_argument("--demo", action="store_true", help="Run console EDA walkthrough")
    parser.add_argument("--web", action="store_true", help="Run BI web dashboard (default)")
    parser.add_argument("--host", default="127.0.0.1", help="Server host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=5001, help="Server port (default: 5001)")
    parser.add_argument("--no-browser", action="store_true", help="Do not auto-open browser")
    return parser


def run_demo(db: DatabaseManager) -> None:
    print("=== COVID-19 SQL Data Exploration (Project 1/4) ===")
    initialize_database(db)
    initialize_tables_and_views(db)
    counts = seed_covid_data(db)
    print(f"1. Seeded rows: {counts}")

    repo = CovidAnalyticsRepository(db)
    g = repo.get_global_numbers()
    print(
        f"2. Global KPIs -> Cases: {g['total_cases']:,} | "
        f"Deaths: {g['total_deaths']:,} | Death %: {g['death_percentage']}%"
    )
    print("3. Top 5 Countries by Infection %:")
    for row in repo.get_country_infection_rates()[:5]:
        print(
            f"   - {row['location']} ({row['continent']}): "
            f"{row['percent_population_infected']}% infected"
        )
    print("4. CTE PopvsVac (India latest 3 snapshots):")
    for row in repo.get_rolling_vaccinations_cte(location="India", limit=3):
        print(
            f"   - {row['report_date']}: rolling={int(row['rolling_people_vaccinated']):,} "
            f"({row['percent_vaccinated']}%)"
        )
    print("5. Temp Table Pipeline verified:", len(repo.get_rolling_vaccinations_temp_table(limit=3)), "rows")


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        db = DatabaseManager(load_config())
    except ValueError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 1

    try:
        if args.check:
            ok, msg = db.test_connection(include_database=False)
            print(msg)
            return 0 if ok else 1

        if args.init:
            initialize_database(db)
            initialize_tables_and_views(db)
            print("Initialized COVID-19 MySQL tables and BI views.")
            return 0

        if args.seed:
            initialize_database(db)
            initialize_tables_and_views(db)
            print(f"Seeded: {seed_covid_data(db)}")
            return 0

        if args.demo:
            run_demo(db)
            return 0

        app = create_app(db, auto_init_seed=True)
        url = f"http://{args.host}:{args.port}/"
        print(f"COVID-19 SQL EDA Dashboard running at {url}")
        if not args.no_browser:
            t = threading.Timer(1.2, webbrowser.open, args=(url,))
            t.daemon = True
            t.start()
        app.run(host=args.host, port=args.port, debug=False)
        return 0
    except DatabaseError as exc:
        print(f"Database error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
