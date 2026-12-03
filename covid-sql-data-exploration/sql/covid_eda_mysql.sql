-- =============================================================================
-- COVID-19 Data Exploration (Alex The Analyst Portfolio Project 1/4)
-- Dialect: MySQL 8.0+
-- Skills: JOINs, CAST/CONVERT, Aggregations, Window Functions, CTEs, Temp Tables, Views
-- =============================================================================

USE covid_eda_db;

-- 1. Select Data that we are going to be starting with
SELECT location, report_date, total_cases, new_cases, total_deaths, population
FROM CovidDeaths
WHERE continent IS NOT NULL AND continent <> ''
ORDER BY location, report_date;

-- 2. Total Cases vs Total Deaths (Likelihood of dying if you contract COVID in a country)
SELECT
    location,
    report_date,
    total_cases,
    total_deaths,
    ROUND((CAST(total_deaths AS DECIMAL(18, 4)) / NULLIF(total_cases, 0)) * 100, 2) AS DeathPercentage
FROM CovidDeaths
WHERE location LIKE '%India%'
  AND continent IS NOT NULL AND continent <> ''
ORDER BY location, report_date;

-- 3. Total Cases vs Population (Percentage of population infected with COVID)
SELECT
    location,
    report_date,
    population,
    total_cases,
    ROUND((CAST(total_cases AS DECIMAL(18, 4)) / NULLIF(population, 0)) * 100, 2) AS PercentPopulationInfected
FROM CovidDeaths
WHERE continent IS NOT NULL AND continent <> ''
ORDER BY location, report_date;

-- 4. Countries with Highest Infection Rate compared to Population
SELECT
    continent,
    location,
    population,
    MAX(total_cases) AS HighestInfectionCount,
    ROUND(MAX((CAST(total_cases AS DECIMAL(18, 4)) / NULLIF(population, 0)) * 100), 2) AS PercentPopulationInfected
FROM CovidDeaths
WHERE continent IS NOT NULL AND continent <> ''
GROUP BY continent, location, population
ORDER BY PercentPopulationInfected DESC;

-- 5. Countries with Highest Death Count per Population (with CAST)
SELECT
    location,
    MAX(CAST(total_deaths AS UNSIGNED)) AS TotalDeathCount
FROM CovidDeaths
WHERE continent IS NOT NULL AND continent <> ''
GROUP BY location
ORDER BY TotalDeathCount DESC;

-- 6. BREAKING THINGS DOWN BY CONTINENT (Showing continents with highest death count)
SELECT
    continent,
    SUM(new_cases) AS TotalCases,
    SUM(CAST(new_deaths AS UNSIGNED)) AS TotalDeathCount
FROM CovidDeaths
WHERE continent IS NOT NULL AND continent <> ''
GROUP BY continent
ORDER BY TotalDeathCount DESC;

-- 7. GLOBAL NUMBERS
SELECT
    SUM(new_cases) AS total_cases,
    SUM(CAST(new_deaths AS DECIMAL(18, 2))) AS total_deaths,
    ROUND((SUM(CAST(new_deaths AS DECIMAL(18, 4))) / NULLIF(SUM(new_cases), 0)) * 100, 2) AS DeathPercentage
FROM CovidDeaths
WHERE continent IS NOT NULL AND continent <> '';

-- 8. Total Population vs Vaccinations (Multi-table JOIN + Window Function SUM() OVER)
SELECT
    dea.continent,
    dea.location,
    dea.report_date,
    dea.population,
    CAST(NULLIF(vac.new_vaccinations, '') AS UNSIGNED) AS new_vaccinations,
    SUM(CAST(NULLIF(vac.new_vaccinations, '') AS UNSIGNED)) OVER (
        PARTITION BY dea.location
        ORDER BY dea.location, dea.report_date
    ) AS RollingPeopleVaccinated
FROM CovidDeaths dea
JOIN CovidVaccinations vac
    ON dea.location = vac.location
   AND dea.report_date = vac.report_date
WHERE dea.continent IS NOT NULL AND dea.continent <> ''
ORDER BY dea.location, dea.report_date;

-- 9. Using CTE to perform calculation on Partition By in previous query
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
        ) AS RollingPeopleVaccinated
    FROM CovidDeaths dea
    JOIN CovidVaccinations vac
        ON dea.location = vac.location
       AND dea.report_date = vac.report_date
    WHERE dea.continent IS NOT NULL AND dea.continent <> ''
)
SELECT
    *,
    ROUND((CAST(RollingPeopleVaccinated AS DECIMAL(18, 4)) / NULLIF(population, 0)) * 100, 2)
        AS PercentPopulationVaccinated
FROM PopvsVac;

-- 10. Using Temp Table to perform calculation on Partition By
DROP TEMPORARY TABLE IF EXISTS PercentPopulationVaccinated;
CREATE TEMPORARY TABLE PercentPopulationVaccinated (
    continent VARCHAR(64),
    location VARCHAR(100),
    report_date DATE,
    population BIGINT,
    new_vaccinations BIGINT,
    rolling_people_vaccinated DECIMAL(18, 2)
);

INSERT INTO PercentPopulationVaccinated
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
JOIN CovidVaccinations vac
    ON dea.location = vac.location
   AND dea.report_date = vac.report_date
WHERE dea.continent IS NOT NULL AND dea.continent <> '';

-- 12. Period-over-Period Growth Rate using LAG() Window Function
WITH MonthlyGrowth AS (
    SELECT
        location,
        report_date,
        new_cases,
        LAG(new_cases, 1, 0) OVER (PARTITION BY location ORDER BY report_date) AS prev_period_cases
    FROM CovidDeaths
    WHERE continent IS NOT NULL AND continent <> ''
)
SELECT
    location,
    report_date,
    new_cases,
    prev_period_cases,
    ROUND(((CAST(new_cases AS DECIMAL(18, 4)) - prev_period_cases) / NULLIF(prev_period_cases, 0)) * 100, 2)
        AS growth_pct
FROM MonthlyGrowth
ORDER BY location, report_date;

SELECT
    *,
    ROUND((rolling_people_vaccinated / NULLIF(population, 0)) * 100, 2) AS PercentVaccinated
FROM PercentPopulationVaccinated;

-- 11. Creating View to store data for later visualizations (Tableau / Power BI)
CREATE OR REPLACE VIEW vw_percent_population_vaccinated AS
SELECT
    dea.continent,
    dea.location,
    dea.report_date,
    dea.population,
    CAST(NULLIF(vac.new_vaccinations, '') AS UNSIGNED) AS new_vaccinations,
    SUM(CAST(NULLIF(vac.new_vaccinations, '') AS UNSIGNED)) OVER (
        PARTITION BY dea.location
        ORDER BY dea.location, dea.report_date
    ) AS RollingPeopleVaccinated
FROM CovidDeaths dea
JOIN CovidVaccinations vac
    ON dea.location = vac.location
   AND dea.report_date = vac.report_date
WHERE dea.continent IS NOT NULL AND dea.continent <> '';

-- 12. Period-over-Period Growth Rate using LAG() Window Function
WITH MonthlyGrowth AS (
    SELECT
        location,
        report_date,
        new_cases,
        LAG(new_cases, 1, 0) OVER (PARTITION BY location ORDER BY report_date) AS prev_period_cases
    FROM CovidDeaths
    WHERE continent IS NOT NULL AND continent <> ''
)
SELECT
    location,
    report_date,
    new_cases,
    prev_period_cases,
    ROUND(((CAST(new_cases AS DECIMAL(18, 4)) - prev_period_cases) / NULLIF(prev_period_cases, 0)) * 100, 2)
        AS growth_pct
FROM MonthlyGrowth
ORDER BY location, report_date;
