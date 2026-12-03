# COVID-19 SQL Data Exploration (Data Analyst Portfolio Project 1/4)

**Live Mobile & Web App:** https://covid-sql-eda-production.up.railway.app

Inspired by **Alex The Analyst's** SQL Data Exploration project, implemented in **MySQL 8.0 + Python + Flask** with an interactive, mobile-friendly BI dashboard and live SQL Query Lab.

## Key SQL Skills Demonstrated

- **Multi-table JOINs**: Joining `CovidDeaths` (`dea`) and `CovidVaccinations` (`vac`) on `(location, report_date)`
- **Type Casting**: `CAST(... AS UNSIGNED)`, `CAST(... AS DECIMAL(18, 4))`, `NULLIF(..., 0)` safe division
- **Aggregations & KPIs**: Infection Rate %, Case Fatality / Death %, Global Totals, Continent & Country rankings
- **Window Functions**: `SUM(CAST(NULLIF(vac.new_vaccinations, '') AS UNSIGNED)) OVER (PARTITION BY dea.location ORDER BY dea.location, dea.report_date)`
- **CTEs (`WITH PopvsVac AS (...)`)**, **Temporary Tables (`CREATE TEMPORARY TABLE`)**, and **BI Views (`CREATE VIEW`)** (`vw_global_numbers`, `vw_continent_death_counts`, `vw_country_infection_rates`, `vw_percent_population_vaccinated`)
- **CSV Export for Tableau / Power BI**: `/export/<view_name>.csv`

## Files

- [sql/covid_eda_mysql.sql](sql/covid_eda_mysql.sql) — Complete standalone MySQL EDA script
- [covid_eda/schema.py](covid_eda/schema.py) — Programmatic DDL for tables & BI views
- [covid_eda/seed.py](covid_eda/seed.py) — 18-country, 6-continent multi-year COVID-19 dataset
- [covid_eda/analytics.py](covid_eda/analytics.py) — Parameterized EDA queries (CTE, Temp Table, Window Functions, Views)
- [covid_eda/web.py](covid_eda/web.py) — Mobile-responsive BI Dashboard & SQL Query Lab
- [main.py](main.py) & [wsgi.py](wsgi.py) — Local CLI/browser launcher & production Gunicorn WSGI entrypoint

## Run Locally

```powershell
cd covid-sql-data-exploration
..\.venv\Scripts\python.exe main.py --demo
..\.venv\Scripts\python.exe main.py --web
```

Open `http://127.0.0.1:5001/` in your browser (or run `pytest -v` to verify).
