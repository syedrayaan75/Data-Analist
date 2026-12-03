-- Reference SQL schema for the BookMyShow Replica (MySQL 8.0+ / InnoDB)
-- Note: bookmyshow/schema.py executes these DDL statements programmatically.

CREATE DATABASE IF NOT EXISTS bookmyshow_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE bookmyshow_db;

CREATE TABLE IF NOT EXISTS cities (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    state VARCHAR(100) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_city_name (name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS theaters (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    city_id INT NOT NULL,
    address VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_theater_city (name, city_id),
    CONSTRAINT fk_theaters_city
        FOREIGN KEY (city_id) REFERENCES cities(id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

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
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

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
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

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
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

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
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_shows_screen
        FOREIGN KEY (screen_id) REFERENCES screens(id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(160) NOT NULL,
    phone VARCHAR(20) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_users_email (email)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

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
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_bookings_show
        FOREIGN KEY (show_id) REFERENCES shows(id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS booking_seats (
    id INT AUTO_INCREMENT PRIMARY KEY,
    booking_id INT NOT NULL,
    show_id INT NOT NULL,
    seat_id INT NOT NULL,
    price DECIMAL(8, 2) NOT NULL,
    UNIQUE KEY uq_show_seat (show_id, seat_id),
    CONSTRAINT fk_bs_booking
        FOREIGN KEY (booking_id) REFERENCES bookings(id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_bs_show
        FOREIGN KEY (show_id) REFERENCES shows(id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_bs_seat
        FOREIGN KEY (seat_id) REFERENCES seats(id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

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
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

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
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_reviews_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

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
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
