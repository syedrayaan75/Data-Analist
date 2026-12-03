"""Seed realistic global COVID-19 deaths & vaccinations time-series into MySQL."""

from __future__ import annotations

from datetime import date

from covid_eda.db import DatabaseManager

# (iso_code, continent, location, population, gdp_per_capita, peak_inf_pct, cfr_pct, vac_coverage_pct)
COUNTRIES: tuple[tuple[str, str, str, int, float, float, float, float], ...] = (
    ("IND", "Asia", "India", 1417173173, 6426.67, 3.16, 1.19, 155.0),
    ("CHN", "Asia", "China", 1425887337, 15308.71, 6.95, 0.14, 244.0),
    ("JPN", "Asia", "Japan", 123951692, 39002.22, 26.8, 0.22, 298.0),
    ("KOR", "Asia", "South Korea", 51815810, 35938.37, 59.8, 0.11, 261.0),
    ("IDN", "Asia", "Indonesia", 275501339, 11188.74, 2.45, 2.38, 162.0),
    ("USA", "North America", "United States", 338289857, 54225.45, 30.6, 1.10, 198.0),
    ("CAN", "North America", "Canada", 38454327, 44017.59, 11.9, 1.13, 250.0),
    ("MEX", "North America", "Mexico", 127504125, 17336.47, 5.9, 4.44, 176.0),
    ("BRA", "South America", "Brazil", 215313498, 14103.45, 17.3, 1.88, 226.0),
    ("ARG", "South America", "Argentina", 45510318, 18933.91, 22.1, 1.30, 248.0),
    ("GBR", "Europe", "United Kingdom", 67508936, 39753.24, 36.1, 0.90, 224.0),
    ("DEU", "Europe", "Germany", 83369843, 45229.25, 45.8, 0.45, 231.0),
    ("FRA", "Europe", "France", 64626628, 38605.67, 61.2, 0.42, 240.0),
    ("ITA", "Europe", "Italy", 59037474, 35220.08, 43.4, 0.74, 244.0),
    ("ESP", "Europe", "Spain", 47558630, 34272.36, 29.1, 0.87, 222.0),
    ("ZAF", "Africa", "South Africa", 59893885, 12294.88, 6.8, 2.52, 64.0),
    ("NGA", "Africa", "Nigeria", 218541212, 5338.45, 0.13, 1.18, 52.0),
    ("AUS", "Oceania", "Australia", 26177413, 44648.71, 43.1, 0.17, 249.0),
)

# 24 monthly snapshots across 2020-2022
MONTHS: tuple[date, ...] = tuple(
    date(year, month, 1)
    for year in (2020, 2021, 2022)
    for month in (1, 3, 5, 7, 9, 11)
) + (
    date(2020, 12, 1),
    date(2021, 12, 1),
    date(2022, 12, 1),
    date(2023, 2, 1),
    date(2023, 4, 1),
    date(2023, 6, 1),
)
SORTED_MONTHS: tuple[date, ...] = tuple(sorted(set(MONTHS)))


def _build_rows() -> tuple[list[tuple[object, ...]], list[tuple[object, ...]]]:
    death_rows: list[tuple[object, ...]] = []
    vac_rows: list[tuple[object, ...]] = []

    continent_totals: dict[tuple[str, date], list[int]] = {}
    total_steps = len(SORTED_MONTHS)

    for iso, continent, location, pop, gdp, peak_inf_pct, cfr_pct, vac_cov_pct in COUNTRIES:
        max_cases = int(pop * (peak_inf_pct / 100.0))
        max_doses = int(pop * (vac_cov_pct / 100.0))
        prev_cases = 0
        prev_deaths = 0
        prev_doses = 0
        prev_tests = 0

        for idx, dt in enumerate(SORTED_MONTHS):
            # S-curve progression across 2020..2023
            progress = (idx + 1) / total_steps
            curve = (progress ** 1.65)
            cum_cases = max(100, int(max_cases * curve))
            new_cases = max(0, cum_cases - prev_cases)
            cum_deaths = max(1, int(cum_cases * (cfr_pct / 100.0)))
            new_deaths = max(0, cum_deaths - prev_deaths)
            icu = max(0, int(new_cases * 0.004))
            hosp = max(0, int(new_cases * 0.028))

            death_rows.append(
                (
                    iso,
                    continent,
                    location,
                    dt.isoformat(),
                    pop,
                    cum_cases,
                    new_cases,
                    cum_deaths,
                    new_deaths,
                    icu,
                    hosp,
                )
            )

            # Vaccinations roll out starting Dec 2020 / Jan 2021
            if dt >= date(2021, 1, 1):
                vac_idx = max(1, idx - 5)
                vac_span = max(1, total_steps - 6)
                vac_prog = min(1.0, (vac_idx / vac_span) ** 0.85)
                cum_doses = int(max_doses * vac_prog)
            else:
                cum_doses = 0

            new_doses = max(0, cum_doses - prev_doses)
            people_vac = int(cum_doses * 0.52)
            people_full = int(cum_doses * 0.41)
            cum_tests = int(cum_cases * 5.8) + (idx + 1) * 250000
            new_tests = max(0, cum_tests - prev_tests)
            pos_rate = round(min(0.45, new_cases / max(1, new_tests)), 4)

            vac_rows.append(
                (
                    iso,
                    continent,
                    location,
                    dt.isoformat(),
                    new_tests,
                    cum_tests,
                    pos_rate,
                    str(new_doses),
                    cum_doses,
                    people_vac,
                    people_full,
                    gdp,
                )
            )

            agg_key = (continent, dt)
            if agg_key not in continent_totals:
                continent_totals[agg_key] = [0, 0, 0, 0, 0, 0]
            continent_totals[agg_key][0] += pop
            continent_totals[agg_key][1] += cum_cases
            continent_totals[agg_key][2] += new_cases
            continent_totals[agg_key][3] += cum_deaths
            continent_totals[agg_key][4] += new_deaths
            continent_totals[agg_key][5] += cum_doses

            prev_cases = cum_cases
            prev_deaths = cum_deaths
            prev_doses = cum_doses
            prev_tests = cum_tests

    # Aggregate continent rows (continent=None, just like OWID dataset in Alex The Analyst)
    for (cont_name, dt), totals in sorted(continent_totals.items()):
        iso = f"OWID_{cont_name[:3].upper()}"
        pop, cum_c, new_c, cum_d, new_d, cum_v = totals
        death_rows.append(
            (iso, None, cont_name, dt.isoformat(), pop, cum_c, new_c, cum_d, new_d, 0, 0)
        )
        vac_rows.append(
            (iso, None, cont_name, dt.isoformat(), 0, 0, 0.0, "0", cum_v, 0, 0, 0.0)
        )

    return death_rows, vac_rows


def seed_covid_data(db: DatabaseManager) -> dict[str, int]:
    """Populate CovidDeaths and CovidVaccinations if empty."""
    with db.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM CovidDeaths")
        row = cur.fetchone()
        if row and int(row[0]) > 0:
            return {"CovidDeaths": 0, "CovidVaccinations": 0}

    death_rows, vac_rows = _build_rows()
    with db.transaction() as cur:
        cur.executemany(
            "INSERT INTO CovidDeaths "
            "(iso_code, continent, location, report_date, population, total_cases, "
            "new_cases, total_deaths, new_deaths, icu_patients, hosp_patients) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            death_rows,
        )
        cur.executemany(
            "INSERT INTO CovidVaccinations "
            "(iso_code, continent, location, report_date, new_tests, total_tests, "
            "positive_rate, new_vaccinations, total_vaccinations, people_vaccinated, "
            "people_fully_vaccinated, gdp_per_capita) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            vac_rows,
        )
    return {
        "CovidDeaths": len(death_rows),
        "CovidVaccinations": len(vac_rows),
    }
