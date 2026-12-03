"""Rich sample dataset for the BookMyShow Replica."""

from __future__ import annotations

from datetime import datetime, timedelta

from bookmyshow.repository import BookMyShowRepository

SAMPLE_CITIES: tuple[tuple[str, str], ...] = (
    ("Mumbai", "Maharashtra"),
    ("Bengaluru", "Karnataka"),
    ("Delhi-NCR", "Delhi"),
    ("Hyderabad", "Telangana"),
    ("Chennai", "Tamil Nadu"),
)

# (city_name, theater_name, address, screens: [(screen_name, screen_type, rows, cols)])
SAMPLE_THEATERS: tuple[tuple[str, str, str, tuple[tuple[str, str, int, int], ...]], ...] = (
    (
        "Mumbai",
        "PVR ICON: Phoenix Palladium",
        "Lower Parel, Mumbai",
        (("IMAX Laser", "IMAX 2D", 6, 10), ("Audi 2", "2D", 6, 10)),
    ),
    (
        "Mumbai",
        "INOX Insignia: Atria Mall",
        "Worli, Mumbai",
        (("Insignia 1", "4DX", 5, 8),),
    ),
    (
        "Bengaluru",
        "PVR: Orion Mall",
        "Rajajinagar, Bengaluru",
        (("IMAX Screen", "IMAX 2D", 6, 10), ("Audi 3", "3D", 6, 10)),
    ),
    (
        "Bengaluru",
        "Cinepolis: Nexus Shantiniketan",
        "Whitefield, Bengaluru",
        (("Screen 1", "2D", 6, 10),),
    ),
    (
        "Delhi-NCR",
        "PVR Director's Cut: Ambience",
        "Vasant Kunj, New Delhi",
        (("Luxe 1", "IMAX 2D", 6, 10),),
    ),
    (
        "Hyderabad",
        "AMB Cinemas: Gachibowli",
        "Gachibowli, Hyderabad",
        (("Laser Screen 1", "2D", 6, 10), ("Screen 2", "3D", 6, 10)),
    ),
    (
        "Chennai",
        "Sathyam Cinemas: Royapettah",
        "Royapettah, Chennai",
        (("Main Screen", "2D", 6, 10),),
    ),
)

SAMPLE_MOVIES: tuple[dict[str, object], ...] = (
    {
        "title": "Inception",
        "language": "English",
        "genre": "Sci-Fi/Thriller",
        "format_type": "IMAX 2D, 2D",
        "duration_mins": 148,
        "certification": "UA",
        "release_year": 2010,
        "description": "A thief who steals corporate secrets through dream-sharing technology is tasked with planting an idea into the mind of a CEO.",
        "director": "Christopher Nolan",
        "cast_list": "Leonardo DiCaprio, Joseph Gordon-Levitt, Elliot Page, Tom Hardy",
        "poster_gradient": "linear-gradient(135deg, #0f172a 0%, #1d4ed8 55%, #dc2626 100%)",
        "poster_url": "/static/posters/inception.jpg",
        "collection_in_mil": 292.60,
    },
    {
        "title": "Interstellar",
        "language": "English",
        "genre": "Sci-Fi/Drama",
        "format_type": "IMAX 2D, 2D",
        "duration_mins": 169,
        "certification": "UA",
        "release_year": 2014,
        "description": "When Earth becomes uninhabitable, a team of explorers travels through a wormhole in search of a new home for humanity.",
        "director": "Christopher Nolan",
        "cast_list": "Matthew McConaughey, Anne Hathaway, Jessica Chastain, Michael Caine",
        "poster_gradient": "linear-gradient(135deg, #090d16 0%, #312e81 55%, #f59e0b 100%)",
        "poster_url": "/static/posters/interstellar.jpg",
        "collection_in_mil": 203.20,
    },
    {
        "title": "The Dark Knight",
        "language": "English",
        "genre": "Action/Crime",
        "format_type": "IMAX 2D, 2D",
        "duration_mins": 152,
        "certification": "UA",
        "release_year": 2008,
        "description": "Batman faces his greatest psychological and physical test when the Joker unleashes chaos on Gotham City.",
        "director": "Christopher Nolan",
        "cast_list": "Christian Bale, Heath Ledger, Aaron Eckhart, Gary Oldman",
        "poster_gradient": "linear-gradient(135deg, #111827 0%, #374151 50%, #e11d48 100%)",
        "poster_url": "/static/posters/the-dark-knight.jpg",
        "collection_in_mil": 534.90,
    },
    {
        "title": "3 Idiots",
        "language": "Hindi",
        "genre": "Comedy/Drama",
        "format_type": "2D",
        "duration_mins": 170,
        "certification": "UA",
        "release_year": 2009,
        "description": "Two friends search for their long-lost college buddy who inspired them to think differently about life and learning.",
        "director": "Rajkumar Hirani",
        "cast_list": "Aamir Khan, R. Madhavan, Sharman Joshi, Kareena Kapoor",
        "poster_gradient": "linear-gradient(135deg, #7c2d12 0%, #ea580c 55%, #facc15 100%)",
        "poster_url": "/static/posters/3-idiots.jpg",
        "collection_in_mil": 90.00,
    },
    {
        "title": "RRR",
        "language": "Telugu",
        "genre": "Action/Drama",
        "format_type": "IMAX 2D, 3D, 2D",
        "duration_mins": 182,
        "certification": "UA",
        "release_year": 2022,
        "description": "A fearless revolutionary and an officer in the British force forge an unlikely bond while fighting for freedom.",
        "director": "S. S. Rajamouli",
        "cast_list": "N. T. Rama Rao Jr., Ram Charan, Alia Bhatt, Ajay Devgn",
        "poster_gradient": "linear-gradient(135deg, #450a0a 0%, #b91c1c 55%, #f97316 100%)",
        "poster_url": "/static/posters/rrr.jpg",
        "collection_in_mil": 160.00,
    },
    {
        "title": "Vikram",
        "language": "Tamil",
        "genre": "Action/Thriller",
        "format_type": "2D, IMAX 2D",
        "duration_mins": 175,
        "certification": "UA",
        "release_year": 2022,
        "description": "A black-ops investigator uncovers a masked syndicate during a high-stakes narcotics investigation.",
        "director": "Lokesh Kanagaraj",
        "cast_list": "Kamal Haasan, Vijay Sethupathi, Fahadh Faasil, Suriya",
        "poster_gradient": "linear-gradient(135deg, #18181b 0%, #7f1d1d 55%, #fbbf24 100%)",
        "poster_url": "/static/posters/vikram.jpg",
        "collection_in_mil": 62.00,
    },
    {
        "title": "Kantara",
        "language": "Kannada",
        "genre": "Action/Folklore",
        "format_type": "2D",
        "duration_mins": 148,
        "certification": "UA",
        "release_year": 2022,
        "description": "Conflict erupts between villagers and forest authorities as ancient folklore and spiritual traditions awaken.",
        "director": "Rishab Shetty",
        "cast_list": "Rishab Shetty, Sapthami Gowda, Kishore, Achyuth Kumar",
        "poster_gradient": "linear-gradient(135deg, #064e3b 0%, #166534 55%, #f59e0b 100%)",
        "poster_url": "/static/posters/kantara.jpg",
        "collection_in_mil": 55.00,
    },
    {
        "title": "Dune: Part Two",
        "language": "English",
        "genre": "Sci-Fi/Adventure",
        "format_type": "IMAX 2D, 4DX, 2D",
        "duration_mins": 166,
        "certification": "UA",
        "release_year": 2024,
        "description": "Paul Atreides unites with Chani and the Fremen while seeking revenge against the conspirators who destroyed his family.",
        "director": "Denis Villeneuve",
        "cast_list": "Timothee Chalamet, Zendaya, Rebecca Ferguson, Javier Bardem",
        "poster_gradient": "linear-gradient(135deg, #451a03 0%, #b45309 55%, #fde047 100%)",
        "poster_url": "/static/posters/dune-part-two.jpg",
        "collection_in_mil": 714.40,
    },
)

SAMPLE_USERS: tuple[tuple[str, str, str], ...] = (
    ("Aarav Sharma", "aarav@bookmyshow.demo", "+91-9820111222"),
    ("Diya Nair", "diya@bookmyshow.demo", "+91-9845222333"),
    ("Rohan Verma", "rohan@bookmyshow.demo", "+91-9811333444"),
    ("Meera Krishnan", "meera@bookmyshow.demo", "+91-9840444555"),
)


SAMPLE_PROMOS: tuple[dict[str, object], ...] = (
    {
        "code": "BMSFIRST",
        "description": "20% off up to ₹150 on your booking",
        "discount_type": "PERCENT",
        "discount_value": 20.0,
        "max_discount": 150.0,
        "min_order": 200.0,
    },
    {
        "code": "WEEKEND100",
        "description": "Flat ₹100 off on orders ₹500 or above",
        "discount_type": "FLAT",
        "discount_value": 100.0,
        "max_discount": 100.0,
        "min_order": 500.0,
    },
    {
        "code": "MOVIELOVER",
        "description": "15% off up to ₹120 on tickets & combos",
        "discount_type": "PERCENT",
        "discount_value": 15.0,
        "max_discount": 120.0,
        "min_order": 150.0,
    },
)


def _sync_promo_codes(repo: BookMyShowRepository) -> int:
    existing = {p.code for p in repo.list_promo_codes()}
    created = 0
    for promo in SAMPLE_PROMOS:
        if promo["code"] not in existing:
            repo.create_promo_code(**promo)  # type: ignore[arg-type]
            created += 1
    return created


def seed_sample_data(repo: BookMyShowRepository) -> dict[str, int]:
    """Populate cities, theaters, screens/seats, movies, shows, promos, users, bookings, and reviews."""
    _sync_promo_codes(repo)
    existing_movies = repo.list_movies(limit=100)
    if repo.list_cities() or existing_movies:
        # Backfill poster_url, director, cast_list on previously seeded movies if empty
        movie_meta = {str(m["title"]): m for m in SAMPLE_MOVIES}
        for movie in existing_movies:
            meta = movie_meta.get(movie.title)
            if not meta:
                continue
            updates: dict[str, object] = {}
            if not movie.poster_url:
                updates["poster_url"] = str(meta["poster_url"])
            if not movie.director:
                updates["director"] = str(meta["director"])
            if not movie.cast_list:
                updates["cast_list"] = str(meta["cast_list"])
            if updates:
                repo.update_movie(movie.id, **updates)
        return {
            "cities": 0,
            "theaters": 0,
            "screens": 0,
            "movies": 0,
            "shows": 0,
            "users": 0,
            "bookings": 0,
            "reviews": 0,
        }

    # 1. Cities
    city_ids: dict[str, int] = {}
    for name, state in SAMPLE_CITIES:
        city_ids[name] = repo.create_city(name, state)

    # 2. Theaters + Screens + Seats
    theater_count = 0
    screen_ids_by_city: dict[str, list[int]] = {c: [] for c in city_ids}
    all_screen_ids: list[int] = []
    for city_name, theater_name, address, screens in SAMPLE_THEATERS:
        tid = repo.create_theater(theater_name, city_ids[city_name], address)
        theater_count += 1
        for sc_name, sc_type, rows, cols in screens:
            sc_id = repo.create_screen_with_seats(
                tid, sc_name, screen_type=sc_type, total_rows=rows, total_cols=cols
            )
            screen_ids_by_city[city_name].append(sc_id)
            all_screen_ids.append(sc_id)

    # 3. Movies
    movie_ids: dict[str, int] = {}
    for movie_data in SAMPLE_MOVIES:
        mid = repo.create_movie(**movie_data)  # type: ignore[arg-type]
        movie_ids[str(movie_data["title"])] = mid

    # 4. Shows across screens (distinct times per screen to respect uq_screen_show_time)
    base_day = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    time_slots = (
        (0, 10, 30, 260.0),
        (0, 14, 15, 320.0),
        (0, 18, 45, 390.0),
        (0, 21, 50, 420.0),
        (1, 11, 15, 280.0),
        (1, 16, 30, 350.0),
        (1, 20, 15, 410.0),
    )
    movie_title_list = list(movie_ids.keys())
    show_ids: list[int] = []
    for sc_idx, screen_id in enumerate(all_screen_ids):
        for slot_idx, (day_offset, hr, mn, price) in enumerate(time_slots):
            title = movie_title_list[(sc_idx * 2 + slot_idx) % len(movie_title_list)]
            dt = base_day + timedelta(days=day_offset, hours=hr, minutes=mn)
            show_ids.append(repo.create_show(movie_ids[title], screen_id, dt, price))

    # 5. Users
    users = [repo.get_or_create_user(name, email, phone) for name, email, phone in SAMPLE_USERS]

    # 6. Initial Bookings (so seat maps show realistic occupied seats right away)
    bookings_created = 0
    for idx, show_id in enumerate(show_ids[:4]):
        _, seats = repo.get_seat_map(show_id)
        # Pick 2-3 middle seats
        chosen = [s.id for s in seats[22:25]] if len(seats) > 25 else [seats[0].id]
        repo.create_booking(
            user_id=users[idx % len(users)].id,
            show_id=show_id,
            seat_ids=chosen,
            payment_method=("UPI", "CARD", "WALLET", "NETBANKING")[idx % 4],
        )
        bookings_created += 1

    # 7. Reviews
    sample_reviews = (
        ("Inception", 0, 9.5, "Mind-bending cinema. Must watch in IMAX!"),
        ("Inception", 1, 9.0, "Hans Zimmer's score hits differently in theaters."),
        ("Interstellar", 0, 9.8, "Emotional, visually breathtaking sci-fi masterpiece."),
        ("Interstellar", 2, 9.4, "The docking scene on an IMAX screen is unforgettable."),
        ("The Dark Knight", 1, 9.7, "Still the gold standard for action-crime cinema."),
        ("3 Idiots", 3, 9.4, "Hilarious and heartfelt—still brings the whole hall together."),
        ("RRR", 2, 9.2, "Pure big-screen spectacle with unbelievable interval energy."),
        ("Vikram", 3, 9.1, "Tight action choreography and an unforgettable background score."),
        ("Kantara", 1, 9.3, "Rooted storytelling and an extraordinary climax."),
        ("Dune: Part Two", 0, 9.3, "Massive scale, sound design, and IMAX visuals."),
    )
    reviews_created = 0
    for title, user_idx, score, comment in sample_reviews:
        repo.upsert_review(movie_ids[title], users[user_idx].id, score, comment)
        reviews_created += 1

    return {
        "cities": len(city_ids),
        "theaters": theater_count,
        "screens": len(all_screen_ids),
        "movies": len(movie_ids),
        "shows": len(show_ids),
        "users": len(users),
        "bookings": bookings_created,
        "reviews": reviews_created,
    }
