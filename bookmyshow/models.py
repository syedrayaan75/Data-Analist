"""Typed domain models for the BookMyShow Replica."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any


def _to_float(value: float | Decimal | int | None, default: float = 0.0) -> float:
    if value is None:
        return default
    return float(value)


def _to_str(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M")
    return str(value)


@dataclass(frozen=True)
class City:
    id: int
    name: str
    state: str

    @classmethod
    def from_row(cls, row: dict[str, Any]) -> City:
        return cls(
            id=int(row["id"]),
            name=str(row["name"]),
            state=str(row["state"]),
        )


@dataclass(frozen=True)
class Theater:
    id: int
    name: str
    city_id: int
    address: str
    city_name: str = ""

    @classmethod
    def from_row(cls, row: dict[str, Any]) -> Theater:
        return cls(
            id=int(row["id"]),
            name=str(row["name"]),
            city_id=int(row["city_id"]),
            address=str(row["address"]),
            city_name=str(row.get("city_name") or ""),
        )


@dataclass(frozen=True)
class Screen:
    id: int
    theater_id: int
    name: str
    screen_type: str
    total_rows: int
    total_cols: int

    @classmethod
    def from_row(cls, row: dict[str, Any]) -> Screen:
        return cls(
            id=int(row["id"]),
            theater_id=int(row["theater_id"]),
            name=str(row["name"]),
            screen_type=str(row["screen_type"]),
            total_rows=int(row["total_rows"]),
            total_cols=int(row["total_cols"]),
        )


@dataclass(frozen=True)
class SeatAvailability:
    id: int
    screen_id: int
    seat_label: str
    row_label: str
    col_num: int
    seat_tier: str
    price_multiplier: float
    price: float
    is_booked: bool

    @classmethod
    def from_row(cls, row: dict[str, Any], base_price: float) -> SeatAvailability:
        multiplier = _to_float(row["price_multiplier"], 1.0)
        return cls(
            id=int(row["id"]),
            screen_id=int(row["screen_id"]),
            seat_label=str(row["seat_label"]),
            row_label=str(row["row_label"]),
            col_num=int(row["col_num"]),
            seat_tier=str(row["seat_tier"]),
            price_multiplier=multiplier,
            price=round(base_price * multiplier, 2),
            is_booked=bool(row.get("is_booked", 0)),
        )


@dataclass(frozen=True)
class Movie:
    id: int
    title: str
    language: str
    genre: str
    format_type: str
    duration_mins: int
    certification: str
    release_year: int
    description: str
    poster_gradient: str
    collection_in_mil: float
    poster_url: str = ""
    director: str = ""
    cast_list: str = ""
    avg_rating: float | None = None
    review_count: int = 0

    @classmethod
    def from_row(cls, row: dict[str, Any]) -> Movie:
        avg_val = row.get("avg_rating")
        return cls(
            id=int(row["id"]),
            title=str(row["title"]),
            language=str(row["language"]),
            genre=str(row["genre"]),
            format_type=str(row["format_type"]),
            duration_mins=int(row["duration_mins"]),
            certification=str(row["certification"]),
            release_year=int(row["release_year"]),
            description=str(row["description"]),
            poster_gradient=str(row["poster_gradient"]),
            poster_url=str(row.get("poster_url") or ""),
            director=str(row.get("director") or ""),
            cast_list=str(row.get("cast_list") or ""),
            collection_in_mil=_to_float(row.get("collection_in_mil")),
            avg_rating=round(float(avg_val), 1) if avg_val is not None else None,
            review_count=int(row.get("review_count") or 0),
        )


@dataclass(frozen=True)
class ShowDetail:
    id: int
    movie_id: int
    screen_id: int
    show_time: str
    base_price: float
    status: str
    movie_title: str = ""
    theater_id: int = 0
    theater_name: str = ""
    theater_address: str = ""
    screen_name: str = ""
    screen_type: str = ""
    city_id: int = 0
    city_name: str = ""
    available_seats: int = 0
    total_seats: int = 0

    @classmethod
    def from_row(cls, row: dict[str, Any]) -> ShowDetail:
        return cls(
            id=int(row["id"]),
            movie_id=int(row["movie_id"]),
            screen_id=int(row["screen_id"]),
            show_time=_to_str(row["show_time"]),
            base_price=_to_float(row["base_price"]),
            status=str(row["status"]),
            movie_title=str(row.get("movie_title") or ""),
            theater_id=int(row.get("theater_id") or 0),
            theater_name=str(row.get("theater_name") or ""),
            theater_address=str(row.get("theater_address") or ""),
            screen_name=str(row.get("screen_name") or ""),
            screen_type=str(row.get("screen_type") or ""),
            city_id=int(row.get("city_id") or 0),
            city_name=str(row.get("city_name") or ""),
            available_seats=int(row.get("available_seats") or 0),
            total_seats=int(row.get("total_seats") or 0),
        )


@dataclass(frozen=True)
class User:
    id: int
    full_name: str
    email: str
    phone: str

    @classmethod
    def from_row(cls, row: dict[str, Any]) -> User:
        return cls(
            id=int(row["id"]),
            full_name=str(row["full_name"]),
            email=str(row["email"]),
            phone=str(row["phone"]),
        )


@dataclass(frozen=True)
class BookingDetail:
    id: int
    booking_code: str
    user_id: int
    user_name: str
    user_email: str
    show_id: int
    movie_id: int
    movie_title: str
    theater_name: str
    screen_name: str
    city_name: str
    show_time: str
    seat_summary: str
    subtotal: float
    convenience_fee: float
    total_amount: float
    status: str
    payment_method: str
    payment_status: str
    transaction_ref: str
    created_at: str
    addons_summary: str = ""
    addons_total: float = 0.0
    gst_amount: float = 0.0
    promo_code: str = ""
    discount_amount: float = 0.0
    payment_details: str = ""

    @classmethod
    def from_row(cls, row: dict[str, Any]) -> BookingDetail:
        return cls(
            id=int(row["id"]),
            booking_code=str(row["booking_code"]),
            user_id=int(row["user_id"]),
            user_name=str(row.get("user_name") or ""),
            user_email=str(row.get("user_email") or ""),
            show_id=int(row["show_id"]),
            movie_id=int(row.get("movie_id") or 0),
            movie_title=str(row.get("movie_title") or ""),
            theater_name=str(row.get("theater_name") or ""),
            screen_name=str(row.get("screen_name") or ""),
            city_name=str(row.get("city_name") or ""),
            show_time=_to_str(row.get("show_time")),
            seat_summary=str(row["seat_summary"]),
            addons_summary=str(row.get("addons_summary") or ""),
            subtotal=_to_float(row["subtotal"]),
            addons_total=_to_float(row.get("addons_total")),
            convenience_fee=_to_float(row["convenience_fee"]),
            gst_amount=_to_float(row.get("gst_amount")),
            promo_code=str(row.get("promo_code") or ""),
            discount_amount=_to_float(row.get("discount_amount")),
            total_amount=_to_float(row["total_amount"]),
            status=str(row["status"]),
            payment_method=str(row.get("payment_method") or ""),
            payment_details=str(row.get("payment_details") or ""),
            payment_status=str(row.get("payment_status") or ""),
            transaction_ref=str(row.get("transaction_ref") or ""),
            created_at=_to_str(row.get("created_at")),
        )


@dataclass(frozen=True)
class PromoCode:
    code: str
    description: str
    discount_type: str
    discount_value: float
    max_discount: float
    min_order: float

    @classmethod
    def from_row(cls, row: dict[str, Any]) -> PromoCode:
        return cls(
            code=str(row["code"]),
            description=str(row["description"]),
            discount_type=str(row["discount_type"]),
            discount_value=_to_float(row["discount_value"]),
            max_discount=_to_float(row["max_discount"]),
            min_order=_to_float(row["min_order"]),
        )


@dataclass(frozen=True)
class MovieReview:
    id: int
    movie_id: int
    movie_title: str
    user_id: int
    reviewer_name: str
    rating: float
    comment: str
    rated_at: str

    @classmethod
    def from_row(cls, row: dict[str, Any]) -> MovieReview:
        return cls(
            id=int(row["id"]),
            movie_id=int(row["movie_id"]),
            movie_title=str(row.get("movie_title") or ""),
            user_id=int(row["user_id"]),
            reviewer_name=str(row.get("reviewer_name") or ""),
            rating=_to_float(row["rating"]),
            comment=str(row.get("comment") or ""),
            rated_at=_to_str(row.get("rated_at")),
        )
