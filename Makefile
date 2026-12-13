.PHONY: setup extract demo build test dbt-docs clean
DB ?= data/jobs.duckdb
export JOBS_DB := $(abspath $(DB))
DBT = cd dbt && uv run dbt

setup:
	uv sync && $(DBT) deps

extract:           ## pull today's snapshot from the live career-page APIs
	uv run python ingestion/extract.py --db $(DB)

demo:              ## offline demo: two fixture snapshots, no network needed for extract
	uv run python ingestion/extract.py --db $(DB) --fixture tests/fixtures/snapshot_a.json --snapshot-date 2026-12-06
	uv run python ingestion/extract.py --db $(DB) --fixture tests/fixtures/snapshot_b.json --snapshot-date 2026-12-13

build:             ## seeds + models + tests
	$(DBT) build

test:
	uv run pytest -q

freshness:
	$(DBT) source freshness

clean:
	rm -rf data dbt/target dbt/logs dbt/dbt_packages
