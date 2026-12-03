"""Flask web application for the BookMyShow Replica."""

from __future__ import annotations

from collections import defaultdict
import os
from pathlib import Path
from typing import Any

from flask import (
    Flask,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from bookmyshow.config import DatabaseConfig, load_config
from bookmyshow.db import (
    ConflictError,
    DatabaseError,
    DatabaseManager,
    RecordNotFoundError,
)
from bookmyshow.repository import ALLOWED_PAYMENT_METHODS, BookMyShowRepository
from bookmyshow.schema import initialize_database, initialize_tables
from bookmyshow.seed import seed_sample_data


def create_app(
    db: DatabaseManager | None = None,
    *,
    auto_init_seed: bool = False,
) -> Flask:
    """Create and configure the BookMyShow Flask application."""
    package_dir = Path(__file__).resolve().parent
    app = Flask(
        __name__,
        template_folder=str(package_dir / "templates"),
        static_folder=str(package_dir / "static"),
    )
    app.secret_key = os.getenv("FLASK_SECRET_KEY", "bookmyshow-local-dev-secret")

    if db is None:
        cfg: DatabaseConfig = load_config()
        db = DatabaseManager(cfg)

    repo = BookMyShowRepository(db)
    app.extensions["db"] = db
    app.extensions["repo"] = repo

    if auto_init_seed:
        initialize_database(db)
        initialize_tables(db)
        seed_sample_data(repo)

    def _current_city_id() -> int | None:
        raw = request.args.get("city_id")
        if raw is not None:
            if raw == "" or raw == "all":
                session.pop("city_id", None)
                return None
            try:
                cid = int(raw)
                session["city_id"] = cid
                return cid
            except ValueError:
                return session.get("city_id")
        return session.get("city_id")

    @app.context_processor
    def inject_nav_context() -> dict[str, Any]:
        cities = repo.list_cities()
        selected_city_id = session.get("city_id")
        selected_city_name = "All Cities"
        for c in cities:
            if c.id == selected_city_id:
                selected_city_name = c.name
                break
        return {
            "nav_cities": cities,
            "selected_city_id": selected_city_id,
            "selected_city_name": selected_city_name,
        }

    # ------------------------------------------------------------------
    # Pages
    # ------------------------------------------------------------------
    @app.get("/")
    def home() -> str:
        city_id = _current_city_id()
        language = request.args.get("language", "").strip() or None
        genre = request.args.get("genre", "").strip() or None
        format_type = request.args.get("format", "").strip() or None
        search = request.args.get("q", "").strip() or None

        movies = repo.list_movies(
            city_id=city_id,
            language=language,
            genre=genre,
            format_type=format_type,
            search=search,
        )
        filters = repo.get_movie_filter_options()
        return render_template(
            "home.html",
            movies=movies,
            filters=filters,
            active_language=language or "",
            active_genre=genre or "",
            active_format=format_type or "",
            search_query=search or "",
        )

    @app.get("/movies/<int:movie_id>")
    def movie_detail(movie_id: int) -> Any:
        city_id = _current_city_id()
        movie = repo.get_movie(movie_id)
        if movie is None:
            flash("Movie not found.", "error")
            return redirect(url_for("home"))

        shows = repo.list_shows_for_movie(movie_id, city_id=city_id)
        shows_by_theater: dict[str, dict[str, Any]] = {}
        for sh in shows:
            key = f"{sh.theater_id}"
            if key not in shows_by_theater:
                shows_by_theater[key] = {
                    "theater_name": sh.theater_name,
                    "theater_address": sh.theater_address,
                    "city_name": sh.city_name,
                    "shows": [],
                }
            shows_by_theater[key]["shows"].append(sh)

        reviews = repo.get_movie_reviews(movie_id)
        return render_template(
            "movie_detail.html",
            movie=movie,
            theaters=list(shows_by_theater.values()),
            reviews=reviews,
        )

    @app.post("/movies/<int:movie_id>/review")
    def submit_review(movie_id: int) -> Any:
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip() or "+91-9000000000"
        rating_raw = request.form.get("rating", "").strip()
        comment = request.form.get("comment", "").strip()

        try:
            rating = float(rating_raw)
            user = repo.get_or_create_user(full_name, email, phone)
            repo.upsert_review(movie_id, user.id, rating, comment)
            flash("Thank you! Your rating and review have been saved.", "success")
        except (ValueError, DatabaseError) as exc:
            flash(f"Could not save review: {exc}", "error")
        return redirect(url_for("movie_detail", movie_id=movie_id))

    @app.get("/shows/<int:show_id>/seats")
    def seat_map(show_id: int) -> Any:
        try:
            show, seats = repo.get_seat_map(show_id)
        except RecordNotFoundError:
            flash("Showtime not found.", "error")
            return redirect(url_for("home"))

        rows: dict[str, dict[str, Any]] = defaultdict(
            lambda: {"tier": "SILVER", "price": show.base_price, "seats": []}
        )
        for seat in seats:
            rows[seat.row_label]["tier"] = seat.seat_tier
            rows[seat.row_label]["price"] = seat.price
            rows[seat.row_label]["seats"].append(seat)

        return render_template(
            "seat_map.html",
            show=show,
            seat_rows=sorted(rows.items()),
            payment_methods=sorted(ALLOWED_PAYMENT_METHODS),
        )

    @app.post("/shows/<int:show_id>/book")
    def book_seats(show_id: int) -> Any:
        seat_ids_raw = request.form.getlist("seat_ids")
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip()
        payment_method = request.form.get("payment_method", "UPI").strip()

        try:
            seat_ids = [int(s) for s in seat_ids_raw]
            user = repo.get_or_create_user(full_name, email, phone)
            booking = repo.create_booking(
                user_id=user.id,
                show_id=show_id,
                seat_ids=seat_ids,
                payment_method=payment_method,
            )
            flash(
                f"Booking confirmed! Ticket code: {booking.booking_code}",
                "success",
            )
            return redirect(url_for("ticket_detail", booking_code=booking.booking_code))
        except (ValueError, ConflictError, RecordNotFoundError, DatabaseError) as exc:
            flash(f"Booking failed: {exc}", "error")
            return redirect(url_for("seat_map", show_id=show_id))

    @app.get("/bookings/<booking_code>")
    def ticket_detail(booking_code: str) -> Any:
        booking = repo.get_booking(booking_code=booking_code)
        if booking is None:
            flash(f"Ticket {booking_code} not found.", "error")
            return redirect(url_for("bookings_list"))
        return render_template("ticket.html", booking=booking)

    @app.get("/bookings")
    def bookings_list() -> str:
        email = request.args.get("email", "").strip().lower()
        all_bookings = repo.list_bookings(limit=100)
        if email:
            all_bookings = [b for b in all_bookings if email in b.user_email.lower()]
        return render_template("bookings.html", bookings=all_bookings, filter_email=email)

    @app.post("/bookings/<int:booking_id>/cancel")
    def cancel_booking_route(booking_id: int) -> Any:
        try:
            booking = repo.cancel_booking(booking_id)
            flash(
                f"Booking {booking.booking_code} cancelled, payment refunded, and seats released.",
                "success",
            )
            return redirect(url_for("ticket_detail", booking_code=booking.booking_code))
        except (ConflictError, RecordNotFoundError, DatabaseError) as exc:
            flash(f"Could not cancel booking: {exc}", "error")
            return redirect(url_for("bookings_list"))

    @app.get("/admin")
    def admin_dashboard() -> str:
        analytics = repo.get_dashboard_analytics()
        movies = repo.list_movies(limit=100)
        screens = repo.list_screens()
        shows = repo.list_all_shows(limit=40)
        return render_template(
            "admin.html",
            analytics=analytics,
            movies=movies,
            screens=screens,
            shows=shows,
        )

    @app.post("/admin/movies")
    def admin_add_movie() -> Any:
        try:
            movie_id = repo.create_movie(
                title=request.form.get("title", ""),
                language=request.form.get("language", ""),
                genre=request.form.get("genre", ""),
                format_type=request.form.get("format_type", "2D"),
                duration_mins=int(request.form.get("duration_mins", "120")),
                certification=request.form.get("certification", "UA"),
                release_year=int(request.form.get("release_year", "2026")),
                description=request.form.get("description", "Now showing in cinemas."),
                poster_url=request.form.get("poster_url", ""),
            )
            flash(f"Added movie (ID {movie_id}).", "success")
        except (ValueError, DatabaseError) as exc:
            flash(f"Could not add movie: {exc}", "error")
        return redirect(url_for("admin_dashboard"))

    @app.post("/admin/shows")
    def admin_add_show() -> Any:
        try:
            raw_dt = request.form.get("show_time", "").strip().replace("T", " ")
            if len(raw_dt) == 16:
                raw_dt += ":00"
            show_id = repo.create_show(
                movie_id=int(request.form.get("movie_id", "0")),
                screen_id=int(request.form.get("screen_id", "0")),
                show_time=raw_dt,
                base_price=float(request.form.get("base_price", "300")),
            )
            flash(f"Scheduled new showtime (ID {show_id}).", "success")
        except (ValueError, DatabaseError) as exc:
            flash(f"Could not schedule show: {exc}", "error")
        return redirect(url_for("admin_dashboard"))

    # ------------------------------------------------------------------
    # Health & JSON APIs
    # ------------------------------------------------------------------
    @app.get("/health")
    def health_check() -> Any:
        ok, detail = db.test_connection(include_database=True)
        status_code = 200 if ok else 503
        return jsonify({"status": "ok" if ok else "error", "detail": detail}), status_code

    @app.get("/api/movies")
    def api_movies() -> Any:
        movies = repo.list_movies(
            city_id=_current_city_id(),
            language=request.args.get("language") or None,
            genre=request.args.get("genre") or None,
            search=request.args.get("q") or None,
        )
        return jsonify([m.__dict__ for m in movies])

    @app.get("/api/shows/<int:show_id>/seats")
    def api_show_seats(show_id: int) -> Any:
        try:
            show, seats = repo.get_seat_map(show_id)
        except RecordNotFoundError as exc:
            return jsonify({"error": str(exc)}), 404
        return jsonify(
            {
                "show": show.__dict__,
                "seats": [s.__dict__ for s in seats],
            }
        )

    @app.post("/api/bookings")
    def api_create_booking() -> Any:
        payload = request.get_json(silent=True) or {}
        try:
            user = repo.get_or_create_user(
                str(payload.get("full_name", "")),
                str(payload.get("email", "")),
                str(payload.get("phone", "")),
            )
            booking = repo.create_booking(
                user_id=user.id,
                show_id=int(payload.get("show_id", 0)),
                seat_ids=payload.get("seat_ids", []),
                payment_method=str(payload.get("payment_method", "UPI")),
            )
            return jsonify(booking.__dict__), 201
        except ConflictError as exc:
            return jsonify({"error": str(exc)}), 409
        except (ValueError, RecordNotFoundError, DatabaseError) as exc:
            return jsonify({"error": str(exc)}), 400

    return app
