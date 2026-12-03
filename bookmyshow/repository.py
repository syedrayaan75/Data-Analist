"""Parameterized CRUD, atomic seat-booking transactions, and analytics for BookMyShow."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Any
import uuid

from bookmyshow.db import (
    ConflictError,
    DatabaseManager,
    QueryExecutionError,
    RecordNotFoundError,
)
from bookmyshow.models import (
    BookingDetail,
    City,
    Movie,
    MovieReview,
    PromoCode,
    SeatAvailability,
    ShowDetail,
    Theater,
    User,
)

ALLOWED_PAYMENT_METHODS = frozenset({"UPI", "CARD", "NETBANKING", "WALLET"})
ALLOWED_FORMATS = frozenset({"2D", "3D", "IMAX 2D", "IMAX 3D", "4DX"})
ALLOWED_CERTIFICATIONS = frozenset({"U", "UA", "A", "S"})

FOOD_COMBOS: tuple[dict[str, Any], ...] = (
    {
        "id": "popcorn_pepsi",
        "name": "Large Salted Popcorn + Pepsi Combo",
        "price": 290.0,
        "tag": "Bestseller",
    },
    {
        "id": "caramel_tub",
        "name": "Caramel Popcorn Tub (Regular)",
        "price": 240.0,
        "tag": "Sweet",
    },
    {
        "id": "nachos_dip",
        "name": "Crispy Nachos + Warm Cheese Dip",
        "price": 210.0,
        "tag": "Snack",
    },
    {
        "id": "cold_coffee",
        "name": "Belgian Cold Coffee (350ml)",
        "price": 160.0,
        "tag": "Beverage",
    },
)
_FOOD_COMBO_MAP = {item["id"]: item for item in FOOD_COMBOS}


def _validate_non_empty(value: str, field_name: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} must not be empty")
    return cleaned


def _validate_positive_int(value: int, field_name: str) -> int:
    if value <= 0:
        raise ValueError(f"{field_name} must be positive, got {value}")
    return value


def _validate_positive_float(value: float, field_name: str) -> float:
    if value <= 0:
        raise ValueError(f"{field_name} must be positive, got {value}")
    return round(float(value), 2)


def _validate_rating(rating: float) -> float:
    val = round(float(rating), 1)
    if not (0.0 <= val <= 10.0):
        raise ValueError(f"rating must be between 0.0 and 10.0, got {rating}")
    return val


def _validate_release_year(year: int) -> int:
    if not (1901 <= year <= 2155):
        raise ValueError(f"release_year must be between 1901 and 2155, got {year}")
    return year


def _escape_like(pattern: str) -> str:
    return (
        pattern.replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )


def _build_update_clause(
    updates: dict[str, Any],
    allowed_columns: frozenset[str],
) -> tuple[str, list[Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    for col, val in updates.items():
        if col not in allowed_columns:
            raise ValueError(f"Column {col!r} is not allowed in update")
        clauses.append(f"{col} = %s")
        params.append(val)
    if not clauses:
        raise ValueError("At least one field must be provided for update")
    return ", ".join(clauses), params


def _seat_tier_for_row(row_idx: int, total_rows: int) -> tuple[str, float]:
    """Assign Silver / Gold / Recliner tier and multiplier based on row position."""
    if row_idx >= max(total_rows - 1, 1):
        return "RECLINER", 1.60
    if row_idx >= 2:
        return "GOLD", 1.25
    return "SILVER", 1.00


class BookMyShowRepository:
    """Data-access layer for the BookMyShow MySQL replica."""

    _MOVIE_UPDATABLE_COLS = frozenset(
        {
            "title",
            "language",
            "genre",
            "format_type",
            "duration_mins",
            "certification",
            "release_year",
            "description",
            "director",
            "cast_list",
            "poster_gradient",
            "poster_url",
            "collection_in_mil",
        }
    )

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # Cities, Theaters, Screens & Seats
    # ------------------------------------------------------------------
    def create_city(self, name: str, state: str) -> int:
        params = (_validate_non_empty(name, "name"), _validate_non_empty(state, "state"))
        with self.db.transaction() as cur:
            cur.execute("INSERT INTO cities (name, state) VALUES (%s, %s)", params)
            return int(cur.lastrowid)

    def list_cities(self) -> list[City]:
        with self.db.cursor(dictionary=True) as cur:
            cur.execute("SELECT id, name, state FROM cities ORDER BY name ASC")
            return [City.from_row(row) for row in cur.fetchall()]

    def create_theater(self, name: str, city_id: int, address: str) -> int:
        params = (
            _validate_non_empty(name, "name"),
            _validate_positive_int(city_id, "city_id"),
            _validate_non_empty(address, "address"),
        )
        with self.db.transaction() as cur:
            cur.execute(
                "INSERT INTO theaters (name, city_id, address) VALUES (%s, %s, %s)",
                params,
            )
            return int(cur.lastrowid)

    def list_theaters(self, *, city_id: int | None = None) -> list[Theater]:
        params: list[Any] = []
        where = ""
        if city_id is not None:
            where = "WHERE t.city_id = %s "
            params.append(city_id)
        sql = (
            "SELECT t.id, t.name, t.city_id, t.address, c.name AS city_name "
            "FROM theaters t "
            "INNER JOIN cities c ON t.city_id = c.id "
            f"{where}"
            "ORDER BY c.name ASC, t.name ASC"
        )
        with self.db.cursor(dictionary=True) as cur:
            cur.execute(sql, tuple(params))
            return [Theater.from_row(row) for row in cur.fetchall()]

    def create_screen_with_seats(
        self,
        theater_id: int,
        name: str,
        *,
        screen_type: str = "2D",
        total_rows: int = 6,
        total_cols: int = 10,
    ) -> int:
        """Create a screen and generate its seat layout atomically in one transaction."""
        if not (1 <= total_rows <= 20):
            raise ValueError(f"total_rows must be between 1 and 20, got {total_rows}")
        if not (1 <= total_cols <= 24):
            raise ValueError(f"total_cols must be between 1 and 24, got {total_cols}")

        screen_params = (
            _validate_positive_int(theater_id, "theater_id"),
            _validate_non_empty(name, "name"),
            _validate_non_empty(screen_type, "screen_type"),
            total_rows,
            total_cols,
        )
        with self.db.transaction() as cur:
            cur.execute(
                "INSERT INTO screens (theater_id, name, screen_type, total_rows, total_cols) "
                "VALUES (%s, %s, %s, %s, %s)",
                screen_params,
            )
            screen_id = int(cur.lastrowid)

            seat_rows: list[tuple[int, str, str, int, str, float]] = []
            for r_idx in range(total_rows):
                row_label = chr(ord("A") + r_idx)
                tier, mult = _seat_tier_for_row(r_idx, total_rows)
                for col in range(1, total_cols + 1):
                    seat_rows.append(
                        (screen_id, f"{row_label}{col}", row_label, col, tier, mult)
                    )
            cur.executemany(
                "INSERT INTO seats "
                "(screen_id, seat_label, row_label, col_num, seat_tier, price_multiplier) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                seat_rows,
            )
            return screen_id

    def list_screens(self, theater_id: int | None = None) -> list[dict[str, Any]]:
        params: list[Any] = []
        where = ""
        if theater_id is not None:
            where = "WHERE s.theater_id = %s "
            params.append(theater_id)
        sql = (
            "SELECT s.id, s.theater_id, s.name, s.screen_type, s.total_rows, s.total_cols, "
            "t.name AS theater_name, c.name AS city_name "
            "FROM screens s "
            "INNER JOIN theaters t ON s.theater_id = t.id "
            "INNER JOIN cities c ON t.city_id = c.id "
            f"{where}"
            "ORDER BY c.name, t.name, s.name"
        )
        with self.db.cursor(dictionary=True) as cur:
            cur.execute(sql, tuple(params))
            return list(cur.fetchall())

    # ------------------------------------------------------------------
    # Movies CRUD & Search
    # ------------------------------------------------------------------
    def create_movie(
        self,
        *,
        title: str,
        language: str,
        genre: str,
        format_type: str = "2D",
        duration_mins: int = 120,
        certification: str = "UA",
        release_year: int = 2026,
        description: str = "Now showing in cinemas near you.",
        director: str = "",
        cast_list: str = "",
        poster_gradient: str = "linear-gradient(135deg, #e11d48, #1e1b4b)",
        poster_url: str = "",
        collection_in_mil: float = 0.0,
    ) -> int:
        if collection_in_mil < 0:
            raise ValueError("collection_in_mil must be non-negative")
        params = (
            _validate_non_empty(title, "title"),
            _validate_non_empty(language, "language"),
            _validate_non_empty(genre, "genre"),
            _validate_non_empty(format_type, "format_type"),
            _validate_positive_int(duration_mins, "duration_mins"),
            _validate_non_empty(certification, "certification"),
            _validate_release_year(release_year),
            _validate_non_empty(description, "description"),
            director.strip(),
            cast_list.strip(),
            _validate_non_empty(poster_gradient, "poster_gradient"),
            poster_url.strip(),
            round(float(collection_in_mil), 2),
        )
        sql = (
            "INSERT INTO movies "
            "(title, language, genre, format_type, duration_mins, certification, "
            "release_year, description, director, cast_list, poster_gradient, poster_url, collection_in_mil) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"
        )
        with self.db.transaction() as cur:
            cur.execute(sql, params)
            return int(cur.lastrowid)

    def get_movie(self, movie_id: int) -> Movie | None:
        sql = (
            "SELECT m.id, m.title, m.language, m.genre, m.format_type, "
            "m.duration_mins, m.certification, m.release_year, m.description, "
            "m.director, m.cast_list, m.poster_gradient, m.poster_url, m.collection_in_mil, "
            "AVG(r.rating) AS avg_rating, COUNT(r.id) AS review_count "
            "FROM movies m "
            "LEFT JOIN reviews r ON m.id = r.movie_id "
            "WHERE m.id = %s "
            "GROUP BY m.id, m.title, m.language, m.genre, m.format_type, "
            "m.duration_mins, m.certification, m.release_year, m.description, "
            "m.director, m.cast_list, m.poster_gradient, m.poster_url, m.collection_in_mil"
        )
        with self.db.cursor(dictionary=True) as cur:
            cur.execute(sql, (movie_id,))
            row = cur.fetchone()
            return Movie.from_row(row) if row else None

    def list_movies(
        self,
        *,
        city_id: int | None = None,
        language: str | None = None,
        genre: str | None = None,
        format_type: str | None = None,
        search: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Movie]:
        if limit <= 0 or limit > 500:
            raise ValueError(f"limit must be between 1 and 500, got {limit}")
        if offset < 0:
            raise ValueError(f"offset must be non-negative, got {offset}")

        where_parts: list[str] = []
        params: list[Any] = []

        if city_id is not None:
            where_parts.append(
                "EXISTS ("
                "SELECT 1 FROM shows sh "
                "INNER JOIN screens sc ON sh.screen_id = sc.id "
                "INNER JOIN theaters th ON sc.theater_id = th.id "
                "WHERE sh.movie_id = m.id AND sh.status = 'SCHEDULED' AND th.city_id = %s"
                ")"
            )
            params.append(city_id)
        if language:
            where_parts.append("m.language = %s")
            params.append(language.strip())
        if genre:
            where_parts.append("m.genre LIKE %s ESCAPE '\\\\'")
            params.append(f"%{_escape_like(genre.strip())}%")
        if format_type:
            where_parts.append("m.format_type LIKE %s ESCAPE '\\\\'")
            params.append(f"%{_escape_like(format_type.strip())}%")
        if search:
            where_parts.append("m.title LIKE %s ESCAPE '\\\\'")
            params.append(f"%{_escape_like(search.strip())}%")

        where_clause = f"WHERE {' AND '.join(where_parts)} " if where_parts else ""
        params.extend([limit, offset])

        sql = (
            "SELECT m.id, m.title, m.language, m.genre, m.format_type, "
            "m.duration_mins, m.certification, m.release_year, m.description, "
            "m.director, m.cast_list, m.poster_gradient, m.poster_url, m.collection_in_mil, "
            "AVG(r.rating) AS avg_rating, COUNT(r.id) AS review_count "
            "FROM movies m "
            "LEFT JOIN reviews r ON m.id = r.movie_id "
            f"{where_clause}"
            "GROUP BY m.id, m.title, m.language, m.genre, m.format_type, "
            "m.duration_mins, m.certification, m.release_year, m.description, "
            "m.director, m.cast_list, m.poster_gradient, m.poster_url, m.collection_in_mil "
            "ORDER BY avg_rating DESC, m.release_year DESC, m.title ASC "
            "LIMIT %s OFFSET %s"
        )
        with self.db.cursor(dictionary=True) as cur:
            cur.execute(sql, tuple(params))
            return [Movie.from_row(row) for row in cur.fetchall()]

    def update_movie(self, movie_id: int, **fields: Any) -> bool:
        cleaned: dict[str, Any] = {}
        for key, value in fields.items():
            if value is None:
                continue
            if key in {"title", "language", "genre", "format_type", "certification", "description", "poster_gradient"}:
                cleaned[key] = _validate_non_empty(str(value), key)
            elif key in {"poster_url", "director", "cast_list"}:
                cleaned[key] = str(value).strip()
            elif key == "duration_mins":
                cleaned[key] = _validate_positive_int(int(value), key)
            elif key == "release_year":
                cleaned[key] = _validate_release_year(int(value))
            elif key == "collection_in_mil":
                val = float(value)
                if val < 0:
                    raise ValueError("collection_in_mil must be non-negative")
                cleaned[key] = round(val, 2)
            else:
                cleaned[key] = value

        set_clause, params = _build_update_clause(cleaned, self._MOVIE_UPDATABLE_COLS)
        params.append(movie_id)
        sql = f"UPDATE movies SET {set_clause} WHERE id = %s"
        with self.db.transaction() as cur:
            cur.execute(sql, tuple(params))
            return cur.rowcount > 0

    def delete_movie(self, movie_id: int) -> bool:
        with self.db.transaction() as cur:
            cur.execute("DELETE FROM movies WHERE id = %s", (movie_id,))
            return cur.rowcount > 0

    def get_movie_filter_options(self) -> dict[str, list[str]]:
        with self.db.cursor(dictionary=True) as cur:
            cur.execute("SELECT DISTINCT language FROM movies ORDER BY language ASC")
            languages = [str(r["language"]) for r in cur.fetchall()]
            cur.execute("SELECT DISTINCT genre FROM movies ORDER BY genre ASC")
            genres = [str(r["genre"]) for r in cur.fetchall()]
            cur.execute("SELECT DISTINCT format_type FROM movies ORDER BY format_type ASC")
            formats = [str(r["format_type"]) for r in cur.fetchall()]
        return {"languages": languages, "genres": genres, "formats": formats}

    # ------------------------------------------------------------------
    # Shows & Seat Map
    # ------------------------------------------------------------------
    def create_show(
        self,
        movie_id: int,
        screen_id: int,
        show_time: str | datetime,
        base_price: float,
    ) -> int:
        if isinstance(show_time, datetime):
            show_time_str = show_time.strftime("%Y-%m-%d %H:%M:%S")
        else:
            show_time_str = _validate_non_empty(show_time, "show_time")
        params = (
            _validate_positive_int(movie_id, "movie_id"),
            _validate_positive_int(screen_id, "screen_id"),
            show_time_str,
            _validate_positive_float(base_price, "base_price"),
        )
        with self.db.transaction() as cur:
            cur.execute(
                "INSERT INTO shows (movie_id, screen_id, show_time, base_price) "
                "VALUES (%s, %s, %s, %s)",
                params,
            )
            return int(cur.lastrowid)

    def _show_base_select(self) -> str:
        return (
            "SELECT sh.id, sh.movie_id, sh.screen_id, sh.show_time, sh.base_price, sh.status, "
            "m.title AS movie_title, "
            "th.id AS theater_id, th.name AS theater_name, th.address AS theater_address, "
            "sc.name AS screen_name, sc.screen_type, "
            "c.id AS city_id, c.name AS city_name, "
            "(SELECT COUNT(*) FROM seats s WHERE s.screen_id = sh.screen_id) AS total_seats, "
            "((SELECT COUNT(*) FROM seats s WHERE s.screen_id = sh.screen_id) - "
            " (SELECT COUNT(*) FROM booking_seats bs WHERE bs.show_id = sh.id)) AS available_seats "
            "FROM shows sh "
            "INNER JOIN movies m ON sh.movie_id = m.id "
            "INNER JOIN screens sc ON sh.screen_id = sc.id "
            "INNER JOIN theaters th ON sc.theater_id = th.id "
            "INNER JOIN cities c ON th.city_id = c.id "
        )

    def get_show(self, show_id: int) -> ShowDetail | None:
        sql = self._show_base_select() + "WHERE sh.id = %s"
        with self.db.cursor(dictionary=True) as cur:
            cur.execute(sql, (show_id,))
            row = cur.fetchone()
            return ShowDetail.from_row(row) if row else None

    def list_shows_for_movie(
        self,
        movie_id: int,
        *,
        city_id: int | None = None,
    ) -> list[ShowDetail]:
        params: list[Any] = [movie_id]
        city_filter = ""
        if city_id is not None:
            city_filter = "AND th.city_id = %s "
            params.append(city_id)
        sql = (
            self._show_base_select()
            + f"WHERE sh.movie_id = %s AND sh.status = 'SCHEDULED' {city_filter}"
            + "ORDER BY th.name ASC, sh.show_time ASC"
        )
        with self.db.cursor(dictionary=True) as cur:
            cur.execute(sql, tuple(params))
            return [ShowDetail.from_row(row) for row in cur.fetchall()]

    def list_all_shows(self, *, city_id: int | None = None, limit: int = 100) -> list[ShowDetail]:
        params: list[Any] = []
        where = "WHERE sh.status = 'SCHEDULED' "
        if city_id is not None:
            where += "AND th.city_id = %s "
            params.append(city_id)
        params.append(limit)
        sql = self._show_base_select() + where + "ORDER BY sh.show_time ASC LIMIT %s"
        with self.db.cursor(dictionary=True) as cur:
            cur.execute(sql, tuple(params))
            return [ShowDetail.from_row(row) for row in cur.fetchall()]

    def get_seat_map(self, show_id: int) -> tuple[ShowDetail, list[SeatAvailability]]:
        show = self.get_show(show_id)
        if show is None:
            raise RecordNotFoundError(f"Show with id={show_id} does not exist")

        sql = (
            "SELECT s.id, s.screen_id, s.seat_label, s.row_label, s.col_num, "
            "s.seat_tier, s.price_multiplier, "
            "CASE WHEN bs.id IS NOT NULL THEN 1 ELSE 0 END AS is_booked "
            "FROM seats s "
            "LEFT JOIN booking_seats bs ON s.id = bs.seat_id AND bs.show_id = %s "
            "WHERE s.screen_id = %s "
            "ORDER BY s.row_label ASC, s.col_num ASC"
        )
        with self.db.cursor(dictionary=True) as cur:
            cur.execute(sql, (show_id, show.screen_id))
            seats = [
                SeatAvailability.from_row(row, show.base_price)
                for row in cur.fetchall()
            ]
        return show, seats

    # ------------------------------------------------------------------
    # Users CRUD
    # ------------------------------------------------------------------
    def get_or_create_user(self, full_name: str, email: str, phone: str) -> User:
        cleaned_name = _validate_non_empty(full_name, "full_name")
        cleaned_email = _validate_non_empty(email, "email").lower()
        cleaned_phone = _validate_non_empty(phone, "phone")

        with self.db.transaction(dictionary=True) as cur:
            cur.execute(
                "SELECT id, full_name, email, phone FROM users WHERE email = %s",
                (cleaned_email,),
            )
            existing = cur.fetchone()
            if existing:
                return User.from_row(existing)
            cur.execute(
                "INSERT INTO users (full_name, email, phone) VALUES (%s, %s, %s)",
                (cleaned_name, cleaned_email, cleaned_phone),
            )
            return User(
                id=int(cur.lastrowid),
                full_name=cleaned_name,
                email=cleaned_email,
                phone=cleaned_phone,
            )

    def list_users(self) -> list[User]:
        with self.db.cursor(dictionary=True) as cur:
            cur.execute("SELECT id, full_name, email, phone FROM users ORDER BY full_name ASC")
            return [User.from_row(row) for row in cur.fetchall()]

    # ------------------------------------------------------------------
    # Promo Codes & Food Combos
    # ------------------------------------------------------------------
    def list_food_combos(self) -> tuple[dict[str, Any], ...]:
        return FOOD_COMBOS

    def create_promo_code(
        self,
        *,
        code: str,
        description: str,
        discount_type: str,
        discount_value: float,
        max_discount: float = 150.0,
        min_order: float = 0.0,
    ) -> int:
        cleaned_code = _validate_non_empty(code, "code").upper()
        dtype = discount_type.strip().upper()
        if dtype not in {"PERCENT", "FLAT"}:
            raise ValueError(f"Unsupported discount_type {discount_type!r}")
        params = (
            cleaned_code,
            _validate_non_empty(description, "description"),
            dtype,
            _validate_positive_float(discount_value, "discount_value"),
            max(0.0, round(float(max_discount), 2)),
            max(0.0, round(float(min_order), 2)),
        )
        with self.db.transaction() as cur:
            cur.execute(
                "INSERT INTO promo_codes "
                "(code, description, discount_type, discount_value, max_discount, min_order, is_active) "
                "VALUES (%s, %s, %s, %s, %s, %s, 1)",
                params,
            )
            return int(cur.lastrowid)

    def list_promo_codes(self) -> list[PromoCode]:
        with self.db.cursor(dictionary=True) as cur:
            cur.execute(
                "SELECT code, description, discount_type, discount_value, max_discount, min_order "
                "FROM promo_codes WHERE is_active = 1 ORDER BY code ASC"
            )
            return [PromoCode.from_row(row) for row in cur.fetchall()]

    @staticmethod
    def _compute_promo_discount(promo: PromoCode, eligible_amount: float) -> float:
        if eligible_amount < promo.min_order:
            raise ValueError(
                f"Promo code {promo.code} requires minimum order ₹{promo.min_order:.0f}"
            )
        if promo.discount_type == "PERCENT":
            raw_disc = eligible_amount * (promo.discount_value / 100.0)
            return round(min(raw_disc, promo.max_discount, eligible_amount), 2)
        return round(min(promo.discount_value, eligible_amount), 2)

    def validate_promo_code(
        self, code: str, eligible_amount: float
    ) -> tuple[PromoCode, float]:
        cleaned = _validate_non_empty(code, "promo_code").upper()
        with self.db.cursor(dictionary=True) as cur:
            cur.execute(
                "SELECT code, description, discount_type, discount_value, max_discount, min_order "
                "FROM promo_codes WHERE code = %s AND is_active = 1",
                (cleaned,),
            )
            row = cur.fetchone()
        if row is None:
            raise ValueError(f"Invalid or expired promo code: {cleaned}")
        promo = PromoCode.from_row(row)
        return promo, self._compute_promo_discount(promo, eligible_amount)

    @staticmethod
    def _resolve_addons(
        addons: dict[str, int] | None,
    ) -> tuple[str, float]:
        if not addons:
            return "", 0.0
        parts: list[str] = []
        total = 0.0
        for item_id, qty in addons.items():
            count = int(qty)
            if count <= 0:
                continue
            combo = _FOOD_COMBO_MAP.get(item_id)
            if combo is None:
                raise ValueError(f"Unknown food combo {item_id!r}")
            if count > 10:
                raise ValueError(f"Quantity for {combo['name']} cannot exceed 10")
            parts.append(f"{count}x {combo['name']}")
            total += float(combo["price"]) * count
        return ", ".join(parts), round(total, 2)

    # ------------------------------------------------------------------
    # Atomic Ticket Booking & Cancellation Transactions
    # ------------------------------------------------------------------
    def create_booking(
        self,
        *,
        user_id: int,
        show_id: int,
        seat_ids: Sequence[int],
        payment_method: str = "UPI",
        payment_details: str = "",
        addons: dict[str, int] | None = None,
        promo_code: str = "",
    ) -> BookingDetail:
        """Atomically book seats, F&B combos, promo discount, GST, and payment."""
        unique_seat_ids = sorted({int(sid) for sid in seat_ids})
        if not unique_seat_ids:
            raise ValueError("Select at least one seat to book")
        if len(unique_seat_ids) > 10:
            raise ValueError("You can book at most 10 seats per transaction")

        method = payment_method.strip().upper()
        if method not in ALLOWED_PAYMENT_METHODS:
            raise ValueError(
                f"Unsupported payment method {payment_method!r}; "
                f"expected one of {sorted(ALLOWED_PAYMENT_METHODS)}"
            )

        addons_summary, addons_total = self._resolve_addons(addons)
        cleaned_promo = promo_code.strip().upper()
        cleaned_details = payment_details.strip()[:120] or method

        booking_code = f"BMS-{uuid.uuid4().hex[:8].upper()}"
        tx_ref = f"TXN-{uuid.uuid4().hex[:12].upper()}"

        try:
            with self.db.transaction(dictionary=True) as cur:
                # 1. Verify user exists
                cur.execute("SELECT id FROM users WHERE id = %s", (user_id,))
                if cur.fetchone() is None:
                    raise RecordNotFoundError(f"User with id={user_id} does not exist")

                # 2. Verify show exists & is scheduled
                cur.execute(
                    "SELECT id, screen_id, base_price, status FROM shows WHERE id = %s",
                    (show_id,),
                )
                show_row = cur.fetchone()
                if show_row is None:
                    raise RecordNotFoundError(f"Show with id={show_id} does not exist")
                if show_row["status"] != "SCHEDULED":
                    raise ConflictError("Cannot book seats for a cancelled show")

                screen_id = int(show_row["screen_id"])
                base_price = float(show_row["base_price"])

                # 3. Validate all requested seats belong to this screen
                placeholders = ", ".join(["%s"] * len(unique_seat_ids))
                cur.execute(
                    f"SELECT id, seat_label, seat_tier, price_multiplier "
                    f"FROM seats WHERE screen_id = %s AND id IN ({placeholders}) "
                    f"ORDER BY row_label ASC, col_num ASC",
                    (screen_id, *unique_seat_ids),
                )
                seat_rows = cur.fetchall()
                if len(seat_rows) != len(unique_seat_ids):
                    raise ValueError(
                        "One or more selected seats do not belong to this show's screen"
                    )

                # 4. Check existing active reservations for this show
                cur.execute(
                    f"SELECT seat_id FROM booking_seats "
                    f"WHERE show_id = %s AND seat_id IN ({placeholders})",
                    (show_id, *unique_seat_ids),
                )
                already_booked = cur.fetchall()
                if already_booked:
                    raise ConflictError(
                        "One or more selected seats have already been booked"
                    )

                # 5. Compute seat prices, F&B, convenience fee, GST, and promo discount
                seat_prices: list[tuple[int, float]] = []
                labels: list[str] = []
                subtotal = 0.0
                for s in seat_rows:
                    price = round(base_price * float(s["price_multiplier"]), 2)
                    seat_prices.append((int(s["id"]), price))
                    labels.append(str(s["seat_label"]))
                    subtotal += price

                subtotal = round(subtotal, 2)
                convenience_fee = round(len(seat_prices) * 28.0 + subtotal * 0.02, 2)
                gst_amount = round(convenience_fee * 0.18, 2)

                discount_amount = 0.0
                applied_promo = ""
                if cleaned_promo:
                    cur.execute(
                        "SELECT code, description, discount_type, discount_value, max_discount, min_order "
                        "FROM promo_codes WHERE code = %s AND is_active = 1",
                        (cleaned_promo,),
                    )
                    promo_row = cur.fetchone()
                    if promo_row is None:
                        raise ValueError(f"Invalid or expired promo code: {cleaned_promo}")
                    promo = PromoCode.from_row(promo_row)
                    discount_amount = self._compute_promo_discount(
                        promo, round(subtotal + addons_total, 2)
                    )
                    applied_promo = promo.code

                total_amount = max(
                    0.0,
                    round(
                        subtotal + addons_total + convenience_fee + gst_amount - discount_amount,
                        2,
                    ),
                )
                seat_summary = ", ".join(labels)

                # 6. Insert booking + booking_seats + payment atomically
                cur.execute(
                    "INSERT INTO bookings "
                    "(booking_code, user_id, show_id, seat_summary, addons_summary, "
                    "subtotal, addons_total, convenience_fee, gst_amount, promo_code, "
                    "discount_amount, total_amount, status) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'CONFIRMED')",
                    (
                        booking_code,
                        user_id,
                        show_id,
                        seat_summary,
                        addons_summary,
                        subtotal,
                        addons_total,
                        convenience_fee,
                        gst_amount,
                        applied_promo,
                        discount_amount,
                        total_amount,
                    ),
                )
                booking_id = int(cur.lastrowid)

                cur.executemany(
                    "INSERT INTO booking_seats (booking_id, show_id, seat_id, price) "
                    "VALUES (%s, %s, %s, %s)",
                    [(booking_id, show_id, sid, price) for sid, price in seat_prices],
                )
                cur.execute(
                    "INSERT INTO payments "
                    "(booking_id, amount, payment_method, payment_details, payment_status, transaction_ref) "
                    "VALUES (%s, %s, %s, %s, 'SUCCESS', %s)",
                    (booking_id, total_amount, method, cleaned_details, tx_ref),
                )
        except QueryExecutionError as exc:
            if "uq_show_seat" in str(exc) or "UNIQUE constraint failed" in str(exc):
                raise ConflictError(
                    "One or more selected seats have already been booked"
                ) from exc
            raise

        booking = self.get_booking(booking_id=booking_id)
        if booking is None:  # pragma: no cover - defensive
            raise RecordNotFoundError("Booking disappeared right after commit")
        return booking

    def cancel_booking(self, booking_id: int) -> BookingDetail:
        """Cancel a booking, refund payment, and release booked seats atomically."""
        with self.db.transaction(dictionary=True) as cur:
            cur.execute("SELECT id, status FROM bookings WHERE id = %s", (booking_id,))
            row = cur.fetchone()
            if row is None:
                raise RecordNotFoundError(f"Booking with id={booking_id} does not exist")
            if row["status"] == "CANCELLED":
                raise ConflictError("Booking is already cancelled")

            cur.execute(
                "UPDATE bookings SET status = 'CANCELLED' WHERE id = %s",
                (booking_id,),
            )
            cur.execute(
                "UPDATE payments SET payment_status = 'REFUNDED' WHERE booking_id = %s",
                (booking_id,),
            )
            cur.execute(
                "DELETE FROM booking_seats WHERE booking_id = %s",
                (booking_id,),
            )

        updated = self.get_booking(booking_id=booking_id)
        if updated is None:  # pragma: no cover - defensive
            raise RecordNotFoundError(f"Booking with id={booking_id} not found")
        return updated

    def _booking_base_select(self) -> str:
        return (
            "SELECT b.id, b.booking_code, b.user_id, u.full_name AS user_name, u.email AS user_email, "
            "b.show_id, sh.movie_id, m.title AS movie_title, "
            "th.name AS theater_name, sc.name AS screen_name, c.name AS city_name, "
            "sh.show_time, b.seat_summary, b.addons_summary, b.subtotal, b.addons_total, "
            "b.convenience_fee, b.gst_amount, b.promo_code, b.discount_amount, b.total_amount, "
            "b.status, p.payment_method, p.payment_details, p.payment_status, p.transaction_ref, b.created_at "
            "FROM bookings b "
            "INNER JOIN users u ON b.user_id = u.id "
            "INNER JOIN shows sh ON b.show_id = sh.id "
            "INNER JOIN movies m ON sh.movie_id = m.id "
            "INNER JOIN screens sc ON sh.screen_id = sc.id "
            "INNER JOIN theaters th ON sc.theater_id = th.id "
            "INNER JOIN cities c ON th.city_id = c.id "
            "LEFT JOIN payments p ON p.booking_id = b.id "
        )

    def get_booking(
        self,
        *,
        booking_id: int | None = None,
        booking_code: str | None = None,
    ) -> BookingDetail | None:
        if booking_id is not None:
            where = "WHERE b.id = %s"
            param: Any = booking_id
        elif booking_code is not None:
            where = "WHERE b.booking_code = %s"
            param = booking_code.strip()
        else:
            raise ValueError("Provide either booking_id or booking_code")

        sql = self._booking_base_select() + where
        with self.db.cursor(dictionary=True) as cur:
            cur.execute(sql, (param,))
            row = cur.fetchone()
            return BookingDetail.from_row(row) if row else None

    def list_bookings(
        self,
        *,
        user_id: int | None = None,
        limit: int = 50,
    ) -> list[BookingDetail]:
        params: list[Any] = []
        where = ""
        if user_id is not None:
            where = "WHERE b.user_id = %s "
            params.append(user_id)
        params.append(limit)
        sql = self._booking_base_select() + where + "ORDER BY b.id DESC LIMIT %s"
        with self.db.cursor(dictionary=True) as cur:
            cur.execute(sql, tuple(params))
            return [BookingDetail.from_row(row) for row in cur.fetchall()]

    # ------------------------------------------------------------------
    # Reviews & Ratings
    # ------------------------------------------------------------------
    def upsert_review(
        self,
        movie_id: int,
        user_id: int,
        rating: float,
        comment: str = "",
    ) -> None:
        valid_rating = _validate_rating(rating)
        cleaned_comment = comment.strip()[:500]
        sql = (
            "INSERT INTO reviews (movie_id, user_id, rating, comment) "
            "VALUES (%s, %s, %s, %s) "
            "ON DUPLICATE KEY UPDATE rating = %s, comment = %s"
        )
        with self.db.transaction() as cur:
            cur.execute(
                sql,
                (
                    movie_id,
                    user_id,
                    valid_rating,
                    cleaned_comment,
                    valid_rating,
                    cleaned_comment,
                ),
            )

    def get_movie_reviews(self, movie_id: int) -> list[MovieReview]:
        sql = (
            "SELECT r.id, r.movie_id, m.title AS movie_title, r.user_id, "
            "u.full_name AS reviewer_name, r.rating, r.comment, r.rated_at "
            "FROM reviews r "
            "INNER JOIN movies m ON r.movie_id = m.id "
            "INNER JOIN users u ON r.user_id = u.id "
            "WHERE r.movie_id = %s "
            "ORDER BY r.rated_at DESC, r.id DESC"
        )
        with self.db.cursor(dictionary=True) as cur:
            cur.execute(sql, (movie_id,))
            return [MovieReview.from_row(row) for row in cur.fetchall()]

    # ------------------------------------------------------------------
    # Analytics Dashboard
    # ------------------------------------------------------------------
    def get_dashboard_analytics(self) -> dict[str, Any]:
        with self.db.cursor(dictionary=True) as cur:
            cur.execute(
                "SELECT "
                "COUNT(*) AS total_bookings, "
                "SUM(CASE WHEN status = 'CONFIRMED' THEN 1 ELSE 0 END) AS confirmed_bookings, "
                "COALESCE(SUM(CASE WHEN status = 'CONFIRMED' THEN total_amount ELSE 0 END), 0) AS total_revenue "
                "FROM bookings"
            )
            booking_totals = cur.fetchone() or {}

            cur.execute("SELECT COUNT(*) AS tickets_sold FROM booking_seats")
            tickets_row = cur.fetchone() or {}

            cur.execute(
                "SELECT m.id, m.title, m.language, m.genre, "
                "COALESCE(SUM(CASE WHEN b.status = 'CONFIRMED' THEN b.total_amount ELSE 0 END), 0) AS revenue, "
                "COUNT(DISTINCT CASE WHEN b.status = 'CONFIRMED' THEN b.id END) AS bookings_count "
                "FROM movies m "
                "LEFT JOIN shows sh ON sh.movie_id = m.id "
                "LEFT JOIN bookings b ON b.show_id = sh.id "
                "GROUP BY m.id, m.title, m.language, m.genre "
                "ORDER BY revenue DESC, bookings_count DESC, m.title ASC "
                "LIMIT 6"
            )
            movie_revenue = cur.fetchall()

            cur.execute(
                "SELECT c.name AS city_name, "
                "COUNT(DISTINCT th.id) AS theater_count, "
                "COUNT(DISTINCT CASE WHEN b.status = 'CONFIRMED' THEN b.id END) AS bookings_count, "
                "COALESCE(SUM(CASE WHEN b.status = 'CONFIRMED' THEN b.total_amount ELSE 0 END), 0) AS revenue "
                "FROM cities c "
                "LEFT JOIN theaters th ON th.city_id = c.id "
                "LEFT JOIN screens sc ON sc.theater_id = th.id "
                "LEFT JOIN shows sh ON sh.screen_id = sc.id "
                "LEFT JOIN bookings b ON b.show_id = sh.id "
                "GROUP BY c.id, c.name "
                "ORDER BY revenue DESC, c.name ASC"
            )
            city_stats = cur.fetchall()

        return {
            "total_bookings": int(booking_totals.get("total_bookings") or 0),
            "confirmed_bookings": int(booking_totals.get("confirmed_bookings") or 0),
            "total_revenue": float(booking_totals.get("total_revenue") or 0.0),
            "tickets_sold": int(tickets_row.get("tickets_sold") or 0),
            "movie_revenue": movie_revenue,
            "city_stats": city_stats,
        }
