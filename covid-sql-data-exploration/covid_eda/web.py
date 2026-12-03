"""Flask web dashboard & BI API for COVID-19 SQL Data Exploration."""

from __future__ import annotations

import csv
import io
import os
from pathlib import Path
from typing import Any

from flask import Flask, Response, jsonify, render_template, request

from covid_eda.analytics import ALLOWED_BI_VIEWS, CovidAnalyticsRepository
from covid_eda.config import load_config
from covid_eda.db import DatabaseManager
from covid_eda.schema import initialize_database, initialize_tables_and_views
from covid_eda.seed import seed_covid_data


def create_app(
    db: DatabaseManager | None = None,
    *,
    auto_init_seed: bool = False,
) -> Flask:
    pkg_dir = Path(__file__).resolve().parent
    app = Flask(
        __name__,
        template_folder=str(pkg_dir / "templates"),
        static_folder=str(pkg_dir / "static"),
    )
    app.secret_key = os.getenv("FLASK_SECRET_KEY", "covid-eda-local-secret")

    if db is None:
        db = DatabaseManager(load_config())

    if auto_init_seed:
        initialize_database(db)
        initialize_tables_and_views(db)
        seed_covid_data(db)

    repo = CovidAnalyticsRepository(db)
    app.extensions["db"] = db
    app.extensions["repo"] = repo

    @app.get("/")
    def dashboard() -> str:
        continent = request.args.get("continent", "").strip() or None
        search = request.args.get("q", "").strip() or None
        selected_country = request.args.get("country", "India").strip() or "India"
        compare_country = request.args.get("compare", "United States").strip() or "United States"

        global_stats = repo.get_global_numbers()
        continents = repo.list_continents()
        countries = repo.list_countries()
        if selected_country not in countries and countries:
            selected_country = countries[0]
        if compare_country not in countries and len(countries) > 1:
            compare_country = countries[1]

        continent_rows = repo.get_continent_breakdown()
        country_rows = repo.get_country_infection_rates(continent=continent, search=search)
        timeseries = repo.get_country_timeseries(selected_country) if countries else []
        global_timeline = repo.get_global_timeline()
        comparison = repo.get_country_comparison([selected_country, compare_country])
        quick_countries = [
            c for c in ("India", "United States", "United Kingdom", "Germany", "Brazil", "Japan")
            if c in countries
        ]

        return render_template(
            "dashboard.html",
            global_stats=global_stats,
            continents=continents,
            countries=countries,
            quick_countries=quick_countries,
            active_continent=continent or "",
            search_query=search or "",
            selected_country=selected_country,
            compare_country=compare_country,
            continent_rows=continent_rows,
            country_rows=country_rows,
            timeseries=timeseries,
            global_timeline=global_timeline,
            comparison=comparison,
        )

    @app.get("/sql-lab")
    def sql_lab() -> str:
        selected_country = request.args.get("country", "India").strip() or "India"
        countries = repo.list_countries()
        if selected_country not in countries and countries:
            selected_country = countries[0]
        queries = repo.get_sql_lab_queries(location=selected_country)
        return render_template(
            "sql_lab.html",
            countries=countries,
            selected_country=selected_country,
            queries=queries,
            bi_views=sorted(ALLOWED_BI_VIEWS),
        )

    @app.get("/export/<view_name>.csv")
    def export_bi_csv(view_name: str) -> Response:
        if view_name not in ALLOWED_BI_VIEWS:
            return Response("Unknown BI view", status=404)
        rows = repo.get_bi_view_preview(view_name, limit=1000)
        buf = io.StringIO()
        if rows:
            writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        return Response(
            buf.getvalue(),
            mimetype="text/csv",
            headers={
                "Content-Disposition": f"attachment; filename={view_name}.csv"
            },
        )

    @app.get("/health")
    def health() -> Any:
        ok, detail = db.test_connection(include_database=True)
        return jsonify({"status": "ok" if ok else "error", "detail": detail}), (
            200 if ok else 503
        )

    @app.get("/api/overview")
    def api_overview() -> Any:
        return jsonify(
            {
                "global": repo.get_global_numbers(),
                "continents": repo.get_continent_breakdown(),
                "countries": repo.get_country_infection_rates(),
            }
        )

    @app.get("/api/country/<location>")
    def api_country(location: str) -> Any:
        return jsonify(
            {
                "location": location,
                "timeseries": repo.get_country_timeseries(location),
            }
        )

    return app
