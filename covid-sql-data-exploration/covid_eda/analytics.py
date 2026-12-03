"""SQL Exploratory Data Analysis (EDA) repository for COVID-19 Deaths & Vaccinations."""

from __future__ import annotations

from typing import Any

from covid_eda.db import DatabaseManager

ALLOWED_BI_VIEWS = frozenset(
    {
        "vw_global_numbers",
        "vw_continent_death_counts",
        "vw_country_infection_rates",
        "vw_percent_population_vaccinated",
    }
)


def _escape_like(pattern: str) -> str:
    return (
        pattern.replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )


def _normalize_row(row: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in row.items():
        if hasattr(v, "isoformat"):
            out[k] = v.isoformat()
        elif isinstance(v, (int, str)) or v is None:
            out[k] = v
        else:
            out[k] = float(v)
    return out


SQL_CTE_POP_VS_VAC = """
WITH PopvsVac AS (
    SELECT
        dea.continent,
        dea.location,
        dea.report_date,
        dea.population,
        CAST(NULLIF(vac.new_vaccinations, '') AS UNSIGNED) AS new_vaccinations,
        SUM(CAST(NULLIF(vac.new_vaccinations, '') AS UNSIGNED)) OVER (
            PARTITION BY dea.location
            ORDER BY dea.location, dea.report_date
        ) AS rolling_people_vaccinated
    FROM CovidDeaths dea
    INNER JOIN CovidVaccinations vac
        ON dea.location = vac.location
       AND dea.report_date = vac.report_date
    WHERE dea.continent IS NOT NULL AND dea.continent <> ''
      {location_filter}
)
SELECT
    continent,
    location,
    report_date,
    population,
    new_vaccinations,
    rolling_people_vaccinated,
    ROUND((CAST(rolling_people_vaccinated AS DECIMAL(18, 4)) / NULLIF(population, 0)) * 100, 2)
        AS percent_vaccinated
FROM PopvsVac
ORDER BY location ASC, report_date DESC
LIMIT %s
"""

SQL_COUNTRY_TIMESERIES = """
SELECT
    dea.continent,
    dea.location,
    dea.report_date,
    dea.population,
    dea.total_cases,
    dea.new_cases,
    dea.total_deaths,
    dea.new_deaths,
    ROUND((CAST(dea.total_deaths AS DECIMAL(18, 4)) / NULLIF(dea.total_cases, 0)) * 100, 2)
        AS death_percentage,
    ROUND((CAST(dea.total_cases AS DECIMAL(18, 4)) / NULLIF(dea.population, 0)) * 100, 2)
        AS percent_population_infected,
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
WHERE dea.location = %s
  AND dea.continent IS NOT NULL AND dea.continent <> ''
ORDER BY dea.report_date ASC
"""


class CovidAnalyticsRepository:
    """Executes analytical SQL queries across CovidDeaths & CovidVaccinations."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def list_continents(self) -> list[str]:
        sql = (
            "SELECT DISTINCT continent FROM CovidDeaths "
            "WHERE continent IS NOT NULL AND continent <> '' "
            "ORDER BY continent ASC"
        )
        with self.db.cursor() as cur:
            cur.execute(sql)
            return [str(r[0]) for r in cur.fetchall()]

    def list_countries(self) -> list[str]:
        sql = (
            "SELECT DISTINCT location FROM CovidDeaths "
            "WHERE continent IS NOT NULL AND continent <> '' "
            "ORDER BY location ASC"
        )
        with self.db.cursor() as cur:
            cur.execute(sql)
            return [str(r[0]) for r in cur.fetchall()]

    def get_global_numbers(self) -> dict[str, Any]:
        with self.db.cursor(dictionary=True) as cur:
            cur.execute("SELECT total_cases, total_deaths, death_percentage FROM vw_global_numbers")
            row = cur.fetchone() or {}
            cur.execute(
                "SELECT SUM(CAST(NULLIF(new_vaccinations, '') AS UNSIGNED)) AS total_vaccinations "
                "FROM CovidVaccinations WHERE continent IS NOT NULL AND continent <> ''"
            )
            vac_row = cur.fetchone() or {}
            cur.execute(
                "SELECT COUNT(DISTINCT location) AS country_count, COUNT(*) AS rows_count "
                "FROM CovidDeaths WHERE continent IS NOT NULL AND continent <> ''"
            )
            meta = cur.fetchone() or {}

        return {
            "total_cases": int(row.get("total_cases") or 0),
            "total_deaths": int(float(row.get("total_deaths") or 0)),
            "death_percentage": float(row.get("death_percentage") or 0.0),
            "total_vaccinations": int(vac_row.get("total_vaccinations") or 0),
            "country_count": int(meta.get("country_count") or 0),
            "rows_count": int(meta.get("rows_count") or 0),
        }

    def get_continent_breakdown(self) -> list[dict[str, Any]]:
        with self.db.cursor(dictionary=True) as cur:
            cur.execute(
                "SELECT continent, total_cases, total_death_count, death_percentage "
                "FROM vw_continent_death_counts"
            )
            return [_normalize_row(r) for r in cur.fetchall()]

    def get_country_infection_rates(
        self,
        *,
        continent: str | None = None,
        search: str | None = None,
    ) -> list[dict[str, Any]]:
        where_parts: list[str] = []
        params: list[Any] = []
        if continent:
            where_parts.append("continent = %s")
            params.append(continent.strip())
        if search:
            where_parts.append("location LIKE %s ESCAPE '\\\\'")
            params.append(f"%{_escape_like(search.strip())}%")

        where_clause = f"WHERE {' AND '.join(where_parts)} " if where_parts else ""
        sql = (
            "SELECT continent, location, population, highest_infection_count, "
            "total_death_count, percent_population_infected, death_percentage "
            f"FROM vw_country_infection_rates {where_clause}"
            "ORDER BY percent_population_infected DESC"
        )
        with self.db.cursor(dictionary=True) as cur:
            cur.execute(sql, tuple(params))
            return [_normalize_row(r) for r in cur.fetchall()]

    def get_country_timeseries(self, location: str) -> list[dict[str, Any]]:
        cleaned = location.strip()
        if not cleaned:
            raise ValueError("location must not be empty")
        with self.db.cursor(dictionary=True) as cur:
            cur.execute(SQL_COUNTRY_TIMESERIES, (cleaned,))
            return [_normalize_row(r) for r in cur.fetchall()]

    def get_rolling_vaccinations_cte(
        self,
        *,
        location: str | None = None,
        limit: int = 30,
    ) -> list[dict[str, Any]]:
        params: list[Any] = []
        loc_filter = ""
        if location:
            loc_filter = "AND dea.location = %s"
            params.append(location.strip())
        params.append(limit)
        sql = SQL_CTE_POP_VS_VAC.format(location_filter=loc_filter)
        with self.db.cursor(dictionary=True) as cur:
            cur.execute(sql, tuple(params))
            return [_normalize_row(r) for r in cur.fetchall()]

    def get_rolling_vaccinations_temp_table(
        self,
        *,
        location: str | None = None,
        limit: int = 30,
    ) -> list[dict[str, Any]]:
        """Demonstrate CREATE TEMPORARY TABLE + INSERT SELECT + Window Function."""
        params: list[Any] = []
        loc_filter = ""
        if location:
            loc_filter = "AND dea.location = %s"
            params.append(location.strip())

        with self.db.cursor(dictionary=True) as cur:
            cur.execute("DROP TEMPORARY TABLE IF EXISTS tmp_percent_vaccinated")
            cur.execute(
                """
                CREATE TEMPORARY TABLE tmp_percent_vaccinated (
                    continent VARCHAR(64),
                    location VARCHAR(100),
                    report_date DATE,
                    population BIGINT,
                    new_vaccinations BIGINT,
                    rolling_people_vaccinated DECIMAL(18, 2)
                )
                """
            )
            cur.execute(
                f"""
                INSERT INTO tmp_percent_vaccinated
                SELECT
                    dea.continent,
                    dea.location,
                    dea.report_date,
                    dea.population,
                    CAST(NULLIF(vac.new_vaccinations, '') AS UNSIGNED),
                    SUM(CAST(NULLIF(vac.new_vaccinations, '') AS UNSIGNED)) OVER (
                        PARTITION BY dea.location
                        ORDER BY dea.location, dea.report_date
                    )
                FROM CovidDeaths dea
                INNER JOIN CovidVaccinations vac
                    ON dea.location = vac.location
                   AND dea.report_date = vac.report_date
                WHERE dea.continent IS NOT NULL AND dea.continent <> ''
                  {loc_filter}
                """,
                tuple(params),
            )
            cur.execute(
                """
                SELECT
                    continent,
                    location,
                    report_date,
                    population,
                    new_vaccinations,
                    rolling_people_vaccinated,
                    ROUND((rolling_people_vaccinated / NULLIF(population, 0)) * 100, 2)
                        AS percent_vaccinated
                FROM tmp_percent_vaccinated
                ORDER BY location ASC, report_date DESC
                LIMIT %s
                """,
                (limit,),
            )
            rows = [_normalize_row(r) for r in cur.fetchall()]
            cur.execute("DROP TEMPORARY TABLE IF EXISTS tmp_percent_vaccinated")
            return rows

    def get_bi_view_preview(self, view_name: str, limit: int = 50) -> list[dict[str, Any]]:
        if view_name not in ALLOWED_BI_VIEWS:
            raise ValueError(f"Unknown BI view {view_name!r}")
        with self.db.cursor(dictionary=True) as cur:
            cur.execute(f"SELECT * FROM `{view_name}` LIMIT %s", (limit,))
            return [_normalize_row(r) for r in cur.fetchall()]

    def get_sql_lab_queries(self, location: str = "India") -> list[dict[str, Any]]:
        """Run and return showcase queries with their exact SQL for the SQL Explorer UI."""
        return [
            {
                "id": "cte_pop_vac",
                "title": "CTE + Multi-Table JOIN + Rolling Window (PopvsVac)",
                "skills": ["CTE (WITH)", "INNER JOIN", "CAST", "SUM() OVER (PARTITION BY)"],
                "sql": SQL_CTE_POP_VS_VAC.format(location_filter="AND dea.location = %s")
                .replace("%s", f"'{location}'", 1)
                .replace("LIMIT %s", "LIMIT 12"),
                "rows": self.get_rolling_vaccinations_cte(location=location, limit=12),
            },
            {
                "id": "temp_table",
                "title": "Temp Table Pipeline (PercentPopulationVaccinated)",
                "skills": ["CREATE TEMPORARY TABLE", "INSERT INTO SELECT", "Window Function"],
                "sql": (
                    "CREATE TEMPORARY TABLE tmp_percent_vaccinated (...);\n"
                    "INSERT INTO tmp_percent_vaccinated\n"
                    "SELECT dea.continent, dea.location, dea.report_date, dea.population,\n"
                    "       CAST(NULLIF(vac.new_vaccinations, '') AS UNSIGNED),\n"
                    "       SUM(CAST(NULLIF(vac.new_vaccinations, '') AS UNSIGNED)) OVER (\n"
                    "           PARTITION BY dea.location ORDER BY dea.location, dea.report_date\n"
                    "       )\n"
                    "FROM CovidDeaths dea\n"
                    "JOIN CovidVaccinations vac ON dea.location = vac.location AND dea.report_date = vac.report_date;"
                ),
                "rows": self.get_rolling_vaccinations_temp_table(location=location, limit=12),
            },
            {
                "id": "bi_view",
                "title": "BI-Ready SQL View (vw_country_infection_rates)",
                "skills": ["CREATE VIEW", "MAX / GROUP BY", "CAST AS DECIMAL"],
                "sql": "SELECT * FROM vw_country_infection_rates ORDER BY percent_population_infected DESC;",
                "rows": self.get_bi_view_preview("vw_country_infection_rates", limit=18),
            },
        ]
