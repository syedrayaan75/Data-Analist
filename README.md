# Data Analyst & Python/MySQL Portfolio (`syedrayaan75/Data-Analist`)

This repository contains two full-stack **Python + MySQL** portfolio projects with live mobile-ready web UIs:

1. **BookMyShow Replica** *(Root directory)* — Interactive ticket booking, tiered cinema hall seat selection, F&B combos, promo offers, payment gateway, QR M-Tickets, and box-office analytics (`https://bookmyshow-web-production.up.railway.app`).
2. **[COVID-19 SQL Data Exploration (Project 1/4)](covid-sql-data-exploration/README.md)** — Alex The Analyst-inspired end-to-end SQL EDA across `CovidDeaths` and `CovidVaccinations` (multi-table `JOIN`s, `CAST`, `SUM() OVER` window functions, CTEs, temp tables, `CREATE VIEW`s, Tableau/Power BI CSV exports, and mobile BI dashboard: `https://covid-sql-eda-production.up.railway.app`).

---

# Project 1: BookMyShow Replica — Python, Flask & MySQL

A complete **BookMyShow** ticket-booking, movie-rating, and box-office analytics replica built with **Python**, **Flask**, and **MySQL 8.0**, configured for **VS Code**.

## Key Features

- **11-Table Normalized MySQL Schema** ([bookmyshow/schema.py](bookmyshow/schema.py), [sql/schema.sql](sql/schema.sql)):
  `cities`, `theaters`, `screens`, `seats`, `movies`, `shows`, `users`, `bookings`, `booking_seats`, `payments`, and `reviews` with foreign keys (`ON DELETE CASCADE`) and unique constraints (`uq_show_seat` preventing double-booking at the database level).
- **Interactive BookMyShow Web UI** ([bookmyshow/web.py](bookmyshow/web.py)):
  - **City Selector & Filters**: Filter movies by city, language, genre, format (`2D`, `3D`, `IMAX 2D`, `4DX`), and title search.
  - **Custom Movie Posters**: Theatrical poster artwork stored in `bookmyshow/static/posters/` with `poster_url` stored in MySQL and gradient fallbacks.
  - **Theater Showtimes & Reviews**: View live seat availability per showtime and submit 0–10 star ratings & audience reviews.
  - **Interactive Seat Map**: Color-coded `Silver`, `Gold`, `Recliner`, `Booked`, and `Selected` seats with live convenience-fee & total calculation.
  - **M-Ticket & Atomic Cancellations**: Generates `BMS-...` ticket codes + `TXN-...` payment refs, and supports instant cancellation with `REFUNDED` status and automatic seat release.
  - **Box Office & Data Analytics Dashboard (`/admin`)**: Real-time SQL aggregations for total confirmed revenue, active tickets sold, revenue by movie, and city-level performance breakdown, plus forms to add movies and schedule shows.
- **Database Engineering Best Practices** ([bookmyshow/db.py](bookmyshow/db.py), [bookmyshow/repository.py](bookmyshow/repository.py)):
  - Context-managed MySQL connections, cursors, and atomic `transaction()` blocks with automatic rollback on errors.
  - 100% parameterized `%s` SQL queries preventing SQL injection (including escaped `LIKE` searches and allowlisted dynamic `UPDATE` columns).
  - Structured error handling (`DatabaseConnectionError`, `QueryExecutionError`, `ConflictError`, `RecordNotFoundError`).
- **VS Code Ready** (`.vscode/settings.json`, `.vscode/launch.json`, `.vscode/extensions.json`):
  - Preconfigured `.venv` interpreter, `pytest` discovery, and **`F5`** launch profiles.

## Project Structure

```text
├── RUN.md                      # Quick run guide with browser link
├── DEPLOY.md                   # Cloud hosting guide (Render + Cloud MySQL for mobile/interview access)
├── wsgi.py                     # Production WSGI entrypoint (Gunicorn)
├── Procfile                    # Process definition for Render / Railway
├── render.yaml                 # Render blueprint config
├── run_app.py                  # One-step launcher (starts server + opens browser)
├── run_app.bat                 # Windows double-click launcher
├── main.py                     # CLI & web server entrypoint
├── bookmyshow/
│   ├── config.py               # .env & environment configuration loader
│   ├── db.py                   # Connection, cursor & transaction context managers
│   ├── models.py               # Typed dataclasses
│   ├── schema.py               # Programmatic MySQL DDL (11 tables)
│   ├── repository.py           # Parameterized CRUD, booking transactions & analytics
│   ├── seed.py                 # Sample cities, theaters, screens, movies, shows & reviews
│   ├── web.py                  # Flask routes & JSON APIs
│   ├── cli.py                  # Interactive CLI & automated walkthrough demo
│   ├── static/
│   │   ├── styles.css
│   │   └── posters/            # Movie poster images (.jpg)
│   └── templates/              # Jinja2 HTML templates
├── sql/
│   └── schema.sql              # Reference MySQL DDL script
├── tests/
│   └── test_bookmyshow.py      # Unit, Flask integration & live MySQL tests
├── .vscode/                    # VS Code settings & F5 debug configs
├── docker-compose.yml          # Optional MySQL 8.4 Docker container
├── .env.example                # Sample environment variables
├── pyproject.toml
└── requirements.txt
```

## Setup & Usage

1. **Configure MySQL credentials**:
   ```powershell
   copy .env.example .env
   # Edit .env with your MYSQL_HOST, MYSQL_PORT, MYSQL_USER, MYSQL_PASSWORD, MYSQL_DATABASE
   ```
   *(Optional)* Start MySQL via Docker if you don't have a local MySQL server:
   ```powershell
   docker compose up -d
   ```

2. **Create virtual environment & install dependencies**:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

3. **Run in 1 command (initializes DB, starts server & opens browser automatically)**:
   ```powershell
   .\.venv\Scripts\python.exe run_app.py
   ```
   *(Or double-click `run_app.bat` on Windows, or see [RUN.md](RUN.md).)*

   Once running, open **[BookMyShow — Movies in All Cities](http://127.0.0.1:5000/)**.

   Additional CLI modes:
   ```powershell
   # Verify MySQL connectivity
   .\.venv\Scripts\python.exe main.py --check

   # Run end-to-end DDL, booking, conflict & analytics demo
   .\.venv\Scripts\python.exe main.py --demo

   # Launch the BookMyShow web app at http://127.0.0.1:5000 (without auto-opening browser)
   .\.venv\Scripts\python.exe main.py --web

   # Or launch the interactive terminal menu
   .\.venv\Scripts\python.exe main.py --cli
   ```

## Cloud Deployment (24/7 Mobile & Interview Link)

See **[DEPLOY.md](DEPLOY.md)** for step-by-step instructions to host this app on **Render** + a free **Cloud MySQL** database (using [wsgi.py](wsgi.py), [Procfile](Procfile), and [render.yaml](render.yaml)) so anyone can open it on mobile.

## Running Tests

```powershell
# Offline unit & Flask web app tests
.\.venv\Scripts\python.exe -m pytest -v

# Include live MySQL integration tests
$env:MYSQL_TEST_LIVE = "1"
.\.venv\Scripts\python.exe -m pytest -v
```
