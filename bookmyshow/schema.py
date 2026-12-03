"""Programmatic DDL operations for initializing the BookMyShow MySQL schema."""

from __future__ import annotations

import re

from bookmyshow.db import DatabaseManager, QueryExecutionError

_VALID_IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")

CREATE_CITIES_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS cities (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    state VARCHAR(100) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_city_name (name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
"""

CREATE_THEATERS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS theaters (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    city_id INT NOT NULL,
    address VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_theater_city (name, city_id),
    CONSTRAINT fk_theaters_city
        FOREIGN KEY (city_id) REFERENCES cities(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
"""

CREATE_SCREENS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS screens (
    id INT AUTO_INCREMENT PRIMARY KEY,
    theater_id INT NOT NULL,
    name VARCHAR(80) NOT NULL,
    screen_type VARCHAR(40) NOT NULL DEFAULT '2D',
    total_rows INT NOT NULL,
    total_cols INT NOT NULL,
    UNIQUE KEY uq_screen_theater (theater_id, name),
    CONSTRAINT fk_screens_theater
        FOREIGN KEY (theater_id) REFERENCES theaters(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
"""

CREATE_SEATS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS seats (
    id INT AUTO_INCREMENT PRIMARY KEY,
    screen_id INT NOT NULL,
    seat_label VARCHAR(10) NOT NULL,
    row_label VARCHAR(4) NOT NULL,
    col_num INT NOT NULL,
    seat_tier VARCHAR(20) NOT NULL DEFAULT 'SILVER',
    price_multiplier DECIMAL(4, 2) NOT NULL DEFAULT 1.00,
    UNIQUE KEY uq_seat_screen (screen_id, seat_label),
    CONSTRAINT fk_seats_screen
        FOREIGN KEY (screen_id) REFERENCES screens(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
"""

CREATE_MOVIES_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS movies (
    id INT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(150) NOT NULL,
    language VARCHAR(60) NOT NULL,
    genre VARCHAR(100) NOT NULL,
    format_type VARCHAR(40) NOT NULL DEFAULT '2D',
    duration_mins INT NOT NULL,
    certification VARCHAR(10) NOT NULL DEFAULT 'UA',
    release_year YEAR NOT NULL,
    description TEXT NOT NULL,
    director VARCHAR(150) NOT NULL DEFAULT '',
    cast_list VARCHAR(300) NOT NULL DEFAULT '',
    poster_gradient VARCHAR(120) NOT NULL DEFAULT 'linear-gradient(135deg, #e11d48, #1e1b4b)',
    poster_url VARCHAR(500) NOT NULL DEFAULT '',
    collection_in_mil DECIMAL(7, 2) NOT NULL DEFAULT 0.00,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_movies_title_year_lang (title, release_year, language)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
"""

CREATE_SHOWS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS shows (
    id INT AUTO_INCREMENT PRIMARY KEY,
    movie_id INT NOT NULL,
    screen_id INT NOT NULL,
    show_time DATETIME NOT NULL,
    base_price DECIMAL(8, 2) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'SCHEDULED',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_screen_show_time (screen_id, show_time),
    CONSTRAINT fk_shows_movie
        FOREIGN KEY (movie_id) REFERENCES movies(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
    CONSTRAINT fk_shows_screen
        FOREIGN KEY (screen_id) REFERENCES screens(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
"""

CREATE_USERS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(160) NOT NULL,
    phone VARCHAR(20) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_users_email (email)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
"""

CREATE_BOOKINGS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS bookings (
    id INT AUTO_INCREMENT PRIMARY KEY,
    booking_code VARCHAR(32) NOT NULL,
    user_id INT NOT NULL,
    show_id INT NOT NULL,
    seat_summary VARCHAR(255) NOT NULL,
    addons_summary VARCHAR(255) NOT NULL DEFAULT '',
    subtotal DECIMAL(10, 2) NOT NULL,
    addons_total DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
    convenience_fee DECIMAL(8, 2) NOT NULL,
    gst_amount DECIMAL(8, 2) NOT NULL DEFAULT 0.00,
    promo_code VARCHAR(40) NOT NULL DEFAULT '',
    discount_amount DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
    total_amount DECIMAL(10, 2) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'CONFIRMED',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_booking_code (booking_code),
    CONSTRAINT fk_bookings_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
    CONSTRAINT fk_bookings_show
        FOREIGN KEY (show_id) REFERENCES shows(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
"""

CREATE_BOOKING_SEATS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS booking_seats (
    id INT AUTO_INCREMENT PRIMARY KEY,
    booking_id INT NOT NULL,
    show_id INT NOT NULL,
    seat_id INT NOT NULL,
    price DECIMAL(8, 2) NOT NULL,
    UNIQUE KEY uq_show_seat (show_id, seat_id),
    CONSTRAINT fk_bs_booking
        FOREIGN KEY (booking_id) REFERENCES bookings(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
    CONSTRAINT fk_bs_show
        FOREIGN KEY (show_id) REFERENCES shows(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
    CONSTRAINT fk_bs_seat
        FOREIGN KEY (seat_id) REFERENCES seats(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
"""

CREATE_PAYMENTS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS payments (
    id INT AUTO_INCREMENT PRIMARY KEY,
    booking_id INT NOT NULL,
    amount DECIMAL(10, 2) NOT NULL,
    payment_method VARCHAR(30) NOT NULL,
    payment_details VARCHAR(120) NOT NULL DEFAULT '',
    payment_status VARCHAR(20) NOT NULL DEFAULT 'SUCCESS',
    transaction_ref VARCHAR(64) NOT NULL,
    paid_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_payment_tx (transaction_ref),
    CONSTRAINT fk_payments_booking
        FOREIGN KEY (booking_id) REFERENCES bookings(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
"""

CREATE_REVIEWS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS reviews (
    id INT AUTO_INCREMENT PRIMARY KEY,
    movie_id INT NOT NULL,
    user_id INT NOT NULL,
    rating DECIMAL(3, 1) NOT NULL,
    comment VARCHAR(500) NOT NULL DEFAULT '',
    rated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_review_movie_user (movie_id, user_id),
    CONSTRAINT chk_review_rating CHECK (rating >= 0.0 AND rating <= 10.0),
    CONSTRAINT fk_reviews_movie
        FOREIGN KEY (movie_id) REFERENCES movies(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
    CONSTRAINT fk_reviews_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
"""

CREATE_PROMO_CODES_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS promo_codes (
    id INT AUTO_INCREMENT PRIMARY KEY,
    code VARCHAR(40) NOT NULL,
    description VARCHAR(200) NOT NULL,
    discount_type VARCHAR(20) NOT NULL DEFAULT 'PERCENT',
    discount_value DECIMAL(8, 2) NOT NULL,
    max_discount DECIMAL(8, 2) NOT NULL DEFAULT 150.00,
    min_order DECIMAL(8, 2) NOT NULL DEFAULT 0.00,
    is_active TINYINT NOT NULL DEFAULT 1,
    UNIQUE KEY uq_promo_code (code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
"""

ALL_TABLE_DDL: tuple[tuple[str, str], ...] = (
    ("cities", CREATE_CITIES_TABLE_SQL),
    ("theaters", CREATE_THEATERS_TABLE_SQL),
    ("screens", CREATE_SCREENS_TABLE_SQL),
    ("seats", CREATE_SEATS_TABLE_SQL),
    ("movies", CREATE_MOVIES_TABLE_SQL),
    ("shows", CREATE_SHOWS_TABLE_SQL),
    ("users", CREATE_USERS_TABLE_SQL),
    ("bookings", CREATE_BOOKINGS_TABLE_SQL),
    ("booking_seats", CREATE_BOOKING_SEATS_TABLE_SQL),
    ("payments", CREATE_PAYMENTS_TABLE_SQL),
    ("reviews", CREATE_REVIEWS_TABLE_SQL),
    ("promo_codes", CREATE_PROMO_CODES_TABLE_SQL),
)


def validate_identifier(identifier: str) -> str:
    """Validate a MySQL database or table identifier to prevent DDL injection."""
    if not _VALID_IDENTIFIER_RE.match(identifier):
        raise ValueError(
            f"Invalid MySQL identifier {identifier!r}: must match ^[A-Za-z_][A-Za-z0-9_]{{0,63}}$"
        )
    return identifier


def initialize_database(db: DatabaseManager) -> None:
    """Create the target MySQL database if not already accessible."""
    db_name = validate_identifier(db.config.database)
    ok, _ = db.test_connection(include_database=True)
    if ok:
        return
    with db.cursor(include_database=False, commit=True) as cur:
        cur.execute(
            f"CREATE DATABASE IF NOT EXISTS `{db_name}` "
            "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
        )


_SCHEMA_MIGRATIONS: tuple[tuple[str, str, str], ...] = (
    ("movies", "poster_url", "VARCHAR(500) NOT NULL DEFAULT ''"),
    ("movies", "director", "VARCHAR(150) NOT NULL DEFAULT ''"),
    ("movies", "cast_list", "VARCHAR(300) NOT NULL DEFAULT ''"),
    ("bookings", "addons_summary", "VARCHAR(255) NOT NULL DEFAULT ''"),
    ("bookings", "addons_total", "DECIMAL(10, 2) NOT NULL DEFAULT 0.00"),
    ("bookings", "gst_amount", "DECIMAL(8, 2) NOT NULL DEFAULT 0.00"),
    ("bookings", "promo_code", "VARCHAR(40) NOT NULL DEFAULT ''"),
    ("bookings", "discount_amount", "DECIMAL(10, 2) NOT NULL DEFAULT 0.00"),
    ("payments", "payment_details", "VARCHAR(120) NOT NULL DEFAULT ''"),
)


def initialize_tables(db: DatabaseManager) -> None:
    """Create all 12 BookMyShow tables and apply idempotent column migrations."""
    with db.transaction() as cur:
        for _, ddl in ALL_TABLE_DDL:
            cur.execute(ddl)
    for table_name, col_name, col_def in _SCHEMA_MIGRATIONS:
        try:
            with db.transaction() as cur:
                cur.execute(f"ALTER TABLE `{table_name}` ADD COLUMN `{col_name}` {col_def}")
        except QueryExecutionError as exc:
            if "duplicate" not in str(exc).lower():
                raise


def drop_tables(db: DatabaseManager) -> None:
    """Drop all tables in reverse foreign-key dependency order."""
    with db.transaction() as cur:
        for table_name, _ in reversed(ALL_TABLE_DDL):
            cur.execute(f"DROP TABLE IF EXISTS `{table_name}`")


def describe_table(db: DatabaseManager, table_name: str) -> list[tuple[object, ...]]:
    """Return ``DESCRIBE <table>`` metadata rows for an allowlisted table."""
    valid_tables = {name for name, _ in ALL_TABLE_DDL}
    if table_name not in valid_tables:
        raise ValueError(
            f"Unknown table {table_name!r}; expected one of {sorted(valid_tables)}"
        )
    with db.cursor() as cur:
        cur.execute(f"DESCRIBE `{table_name}`")
        return list(cur.fetchall())
