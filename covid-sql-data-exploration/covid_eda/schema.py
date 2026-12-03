"""Programmatic DDL for CovidDeaths, CovidVaccinations, and BI Views."""

from __future__ import annotations

import re

from covid_eda.db import DatabaseManager

_VALID_IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")

CREATE_COVID_DEATHS_SQL = """
CREATE TABLE IF NOT EXISTS CovidDeaths (
    id INT AUTO_INCREMENT PRIMARY KEY,
    iso_code VARCHAR(16) NOT NULL,
    continent VARCHAR(64) NULL,
    location VARCHAR(100) NOT NULL,
    report_date DATE NOT NULL,
    population BIGINT NOT NULL,
    total_cases BIGINT NOT NULL DEFAULT 0,
    new_cases BIGINT NOT NULL DEFAULT 0,
    total_deaths BIGINT NOT NULL DEFAULT 0,
    new_deaths BIGINT NOT NULL DEFAULT 0,
    icu_patients INT NOT NULL DEFAULT 0,
    hosp_patients INT NOT NULL DEFAULT 0,
    UNIQUE KEY uq_deaths_loc_date (location, report_date),
    INDEX idx_deaths_continent (continent),
    INDEX idx_deaths_date (report_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
"""

CREATE_COVID_VACCINATIONS_SQL = """
CREATE TABLE IF NOT EXISTS CovidVaccinations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    iso_code VARCHAR(16) NOT NULL,
    continent VARCHAR(64) NULL,
    location VARCHAR(100) NOT NULL,
    report_date DATE NOT NULL,
    new_tests BIGINT NOT NULL DEFAULT 0,
    total_tests BIGINT NOT NULL DEFAULT 0,
    positive_rate DECIMAL(6, 4) NOT NULL DEFAULT 0.0000,
    new_vaccinations VARCHAR(32) NOT NULL DEFAULT '0',
    total_vaccinations BIGINT NOT NULL DEFAULT 0,
    people_vaccinated BIGINT NOT NULL DEFAULT 0,
    people_fully_vaccinated BIGINT NOT NULL DEFAULT 0,
    gdp_per_capita DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    UNIQUE KEY uq_vac_loc_date (location, report_date),
    INDEX idx_vac_continent (continent),
    INDEX idx_vac_date (report_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
"""

VIEWS_DDL: tuple[tuple[str, str], ...] = (
    (
        "vw_global_numbers",
        """
        CREATE VIEW vw_global_numbers AS
        SELECT
            SUM(new_cases) AS total_cases,
            SUM(CAST(new_deaths AS DECIMAL(18, 2))) AS total_deaths,
            ROUND(
                (SUM(CAST(new_deaths AS DECIMAL(18, 4))) / NULLIF(SUM(new_cases), 0)) * 100,
                4
            ) AS death_percentage
        FROM CovidDeaths
        WHERE continent IS NOT NULL AND continent <> ''
        """,
    ),
    (
        "vw_continent_death_counts",
        """
        CREATE VIEW vw_continent_death_counts AS
        SELECT
            continent,
            SUM(new_cases) AS total_cases,
            SUM(CAST(new_deaths AS UNSIGNED)) AS total_death_count,
            ROUND(
                (SUM(CAST(new_deaths AS DECIMAL(18, 4))) / NULLIF(SUM(new_cases), 0)) * 100,
                2
            ) AS death_percentage
        FROM CovidDeaths
        WHERE continent IS NOT NULL AND continent <> ''
        GROUP BY continent
        ORDER BY total_death_count DESC
        """,
    ),
    (
        "vw_country_infection_rates",
        """
        CREATE VIEW vw_country_infection_rates AS
        SELECT
            continent,
            location,
            population,
            MAX(total_cases) AS highest_infection_count,
            MAX(CAST(total_deaths AS UNSIGNED)) AS total_death_count,
            ROUND(MAX((CAST(total_cases AS DECIMAL(18, 4)) / NULLIF(population, 0)) * 100), 2)
                AS percent_population_infected,
            ROUND(
                (MAX(CAST(total_deaths AS DECIMAL(18, 4))) / NULLIF(MAX(total_cases), 0)) * 100,
                2
            ) AS death_percentage
        FROM CovidDeaths
        WHERE continent IS NOT NULL AND continent <> ''
        GROUP BY continent, location, population
        ORDER BY percent_population_infected DESC
        """,
    ),
    (
        "vw_percent_population_vaccinated",
        """
        CREATE VIEW vw_percent_population_vaccinated AS
        SELECT
            dea.continent,
            dea.location,
            dea.report_date,
            dea.population,
            CAST(NULLIF(vac.new_vaccinations, '') AS UNSIGNED) AS new_vaccinations,
            SUM(CAST(NULLIF(vac.new_vaccinations, '') AS UNSIGNED)) OVER (
                PARTITION BY dea.location
                ORDER BY dea.location, dea.report_date
            ) AS rolling_people_vaccinated,
            ROUND(
                (
                    SUM(CAST(NULLIF(vac.new_vaccinations, '') AS DECIMAL(18, 4))) OVER (
                        PARTITION BY dea.location
                        ORDER BY dea.location, dea.report_date
                    ) / NULLIF(dea.population, 0)
                ) * 100,
                2
            ) AS percent_vaccinated
        FROM CovidDeaths dea
        INNER JOIN CovidVaccinations vac
            ON dea.location = vac.location
            AND dea.report_date = vac.report_date
        WHERE dea.continent IS NOT NULL AND dea.continent <> ''
        """,
    ),
    (
        "vw_global_timeline",
        """
        CREATE VIEW vw_global_timeline AS
        SELECT
            dea.report_date,
            SUM(dea.new_cases) AS global_new_cases,
            SUM(CAST(dea.new_deaths AS UNSIGNED)) AS global_new_deaths,
            SUM(CAST(NULLIF(vac.new_vaccinations, '') AS UNSIGNED)) AS global_new_vaccinations,
            ROUND(
                (SUM(CAST(dea.new_deaths AS DECIMAL(18, 4))) / NULLIF(SUM(dea.new_cases), 0)) * 100,
                2
            ) AS monthly_death_percentage
        FROM CovidDeaths dea
        INNER JOIN CovidVaccinations vac
            ON dea.location = vac.location
           AND dea.report_date = vac.report_date
        WHERE dea.continent IS NOT NULL AND dea.continent <> ''
        GROUP BY dea.report_date
        ORDER BY dea.report_date ASC
        """,
    ),
)


def validate_identifier(identifier: str) -> str:
    if not _VALID_IDENTIFIER_RE.match(identifier):
        raise ValueError(f"Invalid MySQL identifier: {identifier!r}")
    return identifier


def initialize_database(db: DatabaseManager) -> None:
    db_name = validate_identifier(db.config.database)
    ok, _ = db.test_connection(include_database=True)
    if ok:
        return
    with db.cursor(include_database=False, commit=True) as cur:
        cur.execute(
            f"CREATE DATABASE IF NOT EXISTS `{db_name}` "
            "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
        )


def initialize_tables_and_views(db: DatabaseManager) -> None:
    with db.transaction() as cur:
        cur.execute(CREATE_COVID_DEATHS_SQL)
        cur.execute(CREATE_COVID_VACCINATIONS_SQL)
        for view_name, view_sql in VIEWS_DDL:
            cur.execute(f"DROP VIEW IF EXISTS `{view_name}`")
            cur.execute(view_sql)
