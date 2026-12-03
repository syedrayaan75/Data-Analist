"""CLI, Flask web server launcher, and automated walkthrough demo for BookMyShow."""

from __future__ import annotations

import argparse
from collections.abc import Callable, Sequence
import sys

from bookmyshow.config import load_config
from bookmyshow.db import ConflictError, DatabaseError, DatabaseManager
from bookmyshow.repository import BookMyShowRepository
from bookmyshow.schema import describe_table, initialize_database, initialize_tables
from bookmyshow.seed import seed_sample_data
from bookmyshow.web import create_app


def _prompt_non_empty(prompt: str, input_fn: Callable[[str], str] = input) -> str:
    while True:
        val = input_fn(prompt).strip()
        if val:
            return val
        print("Value cannot be empty. Please try again.")


def _prompt_int(prompt: str, input_fn: Callable[[str], str] = input) -> int:
    while True:
        raw = input_fn(prompt).strip()
        try:
            return int(raw)
        except ValueError:
            print(f"Invalid integer {raw!r}. Please try again.")


def run_demo(db: DatabaseManager, repo: BookMyShowRepository) -> None:
    """Run an end-to-end BookMyShow DDL, booking, conflict, refund, and analytics demo."""
    print("=== BookMyShow Replica (Python + MySQL) Demo ===")

    print("\n1. Initializing database & 11-table BookMyShow schema (DDL)...")
    initialize_database(db)
    initialize_tables(db)
    for table in ("cities", "theaters", "screens", "seats", "movies", "shows", "bookings", "payments"):
        cols = describe_table(db, table)
        print(f"   - Table `{table}` ready ({len(cols)} columns)")

    print("\n2. Seeding cities, theaters, screens, seats, movies, shows & reviews...")
    counts = seed_sample_data(repo)
    print(f"   - Seed summary: {counts}")

    print("\n3. Parameterized search & SQL injection protection test:")
    payload = "'; DROP TABLE bookings; --"
    assert repo.list_movies(search=payload) == []
    movies = repo.list_movies(search="Inception")
    print(f"   - Search for {payload!r} returned 0 rows (tables intact)")
    print(f"   - Search for 'Inception' matched: {movies[0].title} (★ {movies[0].avg_rating})")

    print("\n4. Transactional seat booking & double-booking conflict protection:")
    shows = repo.list_shows_for_movie(movies[0].id)
    target_show = shows[0]
    _, seats = repo.get_seat_map(target_show.id)
    available = [s for s in seats if not s.is_booked]
    chosen_ids = [available[0].id, available[1].id]

    demo_user = repo.get_or_create_user("Demo Patron", "patron@bookmyshow.demo", "+91-9900011223")
    booking = repo.create_booking(
        user_id=demo_user.id,
        show_id=target_show.id,
        seat_ids=chosen_ids,
        payment_method="UPI",
    )
    print(
        f"   - [BOOKED] {booking.booking_code} | {booking.movie_title} @ {booking.theater_name} "
        f"| Seats: {booking.seat_summary} | Total: ₹{booking.total_amount:.2f}"
    )

    try:
        repo.create_booking(
            user_id=demo_user.id,
            show_id=target_show.id,
            seat_ids=[chosen_ids[0]],
            payment_method="CARD",
        )
    except ConflictError as exc:
        print(f"   - [CONFLICT GUARD] Prevented double-booking cleanly: {exc}")

    print("\n5. Atomic cancellation, refund & seat release:")
    cancelled = repo.cancel_booking(booking.id)
    print(
        f"   - [CANCELLED] {cancelled.booking_code} | booking={cancelled.status}, "
        f"payment={cancelled.payment_status}"
    )

    print("\n6. Box Office Analytics:")
    analytics = repo.get_dashboard_analytics()
    print(
        f"   - Confirmed Bookings: {analytics['confirmed_bookings']} | "
        f"Active Tickets: {analytics['tickets_sold']} | "
        f"Revenue: ₹{analytics['total_revenue']:.2f}"
    )


def run_interactive_cli(
    db: DatabaseManager,
    repo: BookMyShowRepository,
    input_fn: Callable[[str], str] = input,
) -> None:
    """Launch an interactive terminal menu for BookMyShow operations."""
    menu = (
        "\n=== BookMyShow CLI Menu ===\n"
        "1. Initialize schema & seed sample data\n"
        "2. List cities & movies\n"
        "3. View showtimes for a movie\n"
        "4. Book tickets for a show\n"
        "5. List bookings\n"
        "6. Cancel a booking\n"
        "7. View analytics summary\n"
        "0. Exit\n"
    )
    while True:
        print(menu)
        choice = input_fn("Choose an option: ").strip()
        try:
            if choice == "0":
                print("Goodbye!")
                break
            elif choice == "1":
                initialize_database(db)
                initialize_tables(db)
                print(f"Seeded: {seed_sample_data(repo)}")
            elif choice == "2":
                print("Cities:", ", ".join(c.name for c in repo.list_cities()))
                for m in repo.list_movies():
                    print(
                        f"[{m.id}] {m.title} ({m.language}, {m.format_type}) "
                        f"- ★ {m.avg_rating or 'N/A'}"
                    )
            elif choice == "3":
                mid = _prompt_int("Movie ID: ", input_fn)
                for sh in repo.list_shows_for_movie(mid):
                    print(
                        f"Show [{sh.id}] {sh.city_name} | {sh.theater_name} ({sh.screen_name}) "
                        f"| {sh.show_time} | ₹{sh.base_price:.0f} | {sh.available_seats}/{sh.total_seats} free"
                    )
            elif choice == "4":
                sid = _prompt_int("Show ID: ", input_fn)
                show, seats = repo.get_seat_map(sid)
                free = [s for s in seats if not s.is_booked]
                print(f"Available seats for {show.movie_title}: {', '.join(s.seat_label for s in free[:20])}...")
                raw_labels = _prompt_non_empty("Enter seat labels (e.g. A1,A2): ", input_fn)
                wanted = {lbl.strip().upper() for lbl in raw_labels.split(",") if lbl.strip()}
                label_to_id = {s.seat_label: s.id for s in seats}
                seat_ids = [label_to_id[lbl] for lbl in wanted if lbl in label_to_id]
                name = _prompt_non_empty("Your Name: ", input_fn)
                email = _prompt_non_empty("Your Email: ", input_fn)
                phone = _prompt_non_empty("Phone: ", input_fn)
                user = repo.get_or_create_user(name, email, phone)
                booking = repo.create_booking(user_id=user.id, show_id=sid, seat_ids=seat_ids)
                print(f"Booked! Code={booking.booking_code}, Total=₹{booking.total_amount:.2f}")
            elif choice == "5":
                for b in repo.list_bookings():
                    print(
                        f"[{b.id}] {b.booking_code} | {b.movie_title} | {b.seat_summary} "
                        f"| ₹{b.total_amount:.2f} | {b.status}/{b.payment_status}"
                    )
            elif choice == "6":
                bid = _prompt_int("Booking ID to cancel: ", input_fn)
                b = repo.cancel_booking(bid)
                print(f"Cancelled {b.booking_code} (payment {b.payment_status}).")
            elif choice == "7":
                print(repo.get_dashboard_analytics())
            else:
                print(f"Unknown option {choice!r}.")
        except (DatabaseError, ValueError) as exc:
            print(f"Error: {exc}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="BookMyShow Replica (Python + Flask + MySQL)")
    parser.add_argument("--env-file", default=None, help="Optional .env file path")
    parser.add_argument("--check", action="store_true", help="Verify MySQL connection and exit")
    parser.add_argument("--init", action="store_true", help="Initialize database & tables and exit")
    parser.add_argument("--seed", action="store_true", help="Seed sample BookMyShow data and exit")
    parser.add_argument("--demo", action="store_true", help="Run automated end-to-end demo")
    parser.add_argument("--cli", action="store_true", help="Run interactive terminal CLI")
    parser.add_argument("--web", action="store_true", help="Launch BookMyShow Flask web server (default)")
    parser.add_argument("--host", default="127.0.0.1", help="Web server host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=5000, help="Web server port (default: 5000)")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        config = load_config(args.env_file)
    except ValueError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 1

    db = DatabaseManager(config)
    repo = BookMyShowRepository(db)

    try:
        if args.check:
            ok, msg = db.test_connection(include_database=False)
            print(msg)
            return 0 if ok else 1

        if args.init:
            initialize_database(db)
            initialize_tables(db)
            print(f"Initialized database `{config.database}` and 11 BookMyShow tables.")
            return 0

        if args.seed:
            initialize_database(db)
            initialize_tables(db)
            print(f"Seeded data: {seed_sample_data(repo)}")
            return 0

        if args.demo:
            run_demo(db, repo)
            return 0

        if args.cli:
            run_interactive_cli(db, repo)
            return 0

        app = create_app(db, auto_init_seed=True)
        print(f"BookMyShow Replica running at http://{args.host}:{args.port}")
        app.run(host=args.host, port=args.port, debug=False)
        return 0
    except DatabaseError as exc:
        print(f"Database error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
