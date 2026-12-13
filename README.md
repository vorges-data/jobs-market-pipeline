# Jobs Market Pipeline

An ELT pipeline that tracks the European **data & AI job market** from public career-page APIs, built with **Python, DuckDB, dbt and Airflow**. Every day it takes a snapshot of open postings, models them into a tested star-style warehouse, and publishes a ranked shortlist of roles that fit a target profile.

It runs for real: one execution pulls ~7,000 postings from 22 companies (Greenhouse and Ashby APIs).

```mermaid
flowchart LR
    A[Greenhouse API] --> E
    B[Ashby API] --> E
    E[extract.py<br/>idempotent daily snapshot] --> R[(raw.job_postings<br/>DuckDB)]
    R --> S[stg_job_postings<br/>clean + dedupe]
    S --> I1[int_postings_roles<br/>seed rules]
    S --> I2[int_postings_countries<br/>seed aliases]
    I1 --> F[fct_job_postings]
    I2 --> FC[fct_posting_countries]
    F --> M1[mart_market_summary]
    FC --> M1
    F --> M2[mart_shortlist]
    FC --> M2
    F --> D[dim_companies]
```

Airflow orchestrates: `extract → dbt build (seeds, models, 19 tests) → source freshness → log shortlist`. If any dbt test fails, the DAG fails and later tasks do not run.

## Design decisions
- **Daily snapshots, not overwrites.** `raw.job_postings` keeps one partition per `snapshot_date`; re-running a day replaces only that day (idempotent), so history accumulates and models can derive `first_seen_date`, `days_open` and "new this week".
- **Business logic lives in seeds, not SQL.** Role classification (`role_rules.csv`, first matching priority wins) and location→country mapping (`country_aliases.csv`) are version-controlled data that anyone can review and change.
- **Explicit grain on every model**, enforced with `dbt_utils.unique_combination_of_columns`. A posting listed in two countries appears twice in `fct_posting_countries` by design.
- **Tests as a quality gate**: uniqueness, not-null, accepted values/ranges, plus singular tests (the shortlist must never contain senior titles; no snapshot in the future). Source freshness warns after 2 days.
- **Guardrail in extraction**: the load aborts if fewer than 5 companies respond, so a network failure cannot silently wipe a day.
- **DuckDB** keeps the project free and runnable anywhere; swapping to Snowflake/BigQuery/Redshift only changes `profiles.yml` and the loader.

## Run it
Requires [uv](https://docs.astral.sh/uv/).

```bash
make setup      # install Python deps and dbt packages
make demo       # offline: loads two fixture snapshots (no network)
make build      # dbt seeds + models + tests
```

Live data:
```bash
make extract && make build
uv run python -c "import duckdb; duckdb.connect('data/jobs.duckdb', read_only=True).sql('select company, title, country, fit_score from mart_shortlist limit 20').show()"
```

Airflow (local):
```bash
docker compose up --build   # UI on http://localhost:8080, DAG: jobs_market_daily
```
The DAG also runs without Docker: install `apache-airflow`, point `AIRFLOW__CORE__DAGS_FOLDER` to `dags/`, then `airflow dags test jobs_market_daily 2026-12-13`.

## What I verified
- `pytest` (parsers, idempotent load), `ruff`, and `dbt build` (29 checks) on offline fixtures and on live data.
- `airflow dags test` ran the full DAG on Airflow 3 with live data.
- The Docker image is provided for convenience and is not part of CI.

## Limitations
- Only Greenhouse and Ashby boards; location parsing is alias-based, so unusual location strings land in `Unknown`.
- Role families are keyword rules, not a model. A natural next step is classifying descriptions with an LLM and evaluating it against hand-labelled rows.
- Postings are not deduplicated across sources if the same job is posted on two boards.

## Layout
```
ingestion/   extract.py (API -> DuckDB)
dbt/         staging, intermediate and mart models, seeds, tests
dags/        Airflow DAG
tests/       pytest + offline fixtures
```
