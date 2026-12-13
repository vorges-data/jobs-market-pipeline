"""Extract: pull open postings from public Greenhouse / Ashby career-page APIs and
load one dated snapshot into DuckDB (raw.job_postings). Idempotent per snapshot_date."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import urllib.error
import urllib.request
from pathlib import Path

import duckdb
import yaml

log = logging.getLogger("extract")
ROOT = Path(__file__).resolve().parent.parent
GREENHOUSE_URL = "https://boards-api.greenhouse.io/v1/boards/{board}/jobs"
ASHBY_URL = "https://api.ashbyhq.com/posting-api/job-board/{board}"

COLUMNS = ["snapshot_date", "source", "company", "job_id", "title", "location", "department",
           "employment_type", "workplace_type", "is_remote", "published_at", "updated_at", "url", "loaded_at"]

DDL = """
create schema if not exists raw;
create table if not exists raw.job_postings (
    snapshot_date date, source varchar, company varchar, job_id varchar, title varchar,
    location varchar, department varchar, employment_type varchar, workplace_type varchar,
    is_remote boolean, published_at timestamp, updated_at timestamp, url varchar, loaded_at timestamp
);
"""


def http_json(url: str, timeout: int = 40):
    req = urllib.request.Request(url, headers={"User-Agent": "jobs-market-pipeline/0.1"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.load(resp)


def parse_greenhouse(company: str, payload: dict, snapshot: dt.date, now: dt.datetime) -> list[tuple]:
    rows = []
    for j in payload.get("jobs", []):
        rows.append((snapshot, "greenhouse", company, str(j["id"]), j.get("title"),
                     (j.get("location") or {}).get("name"), None, None, None, None,
                     j.get("first_published"), j.get("updated_at"), j.get("absolute_url"), now))
    return rows


def parse_ashby(company: str, payload: dict, snapshot: dt.date, now: dt.datetime) -> list[tuple]:
    rows = []
    for j in payload.get("jobs", []):
        locs = [j.get("location") or ""] + [s.get("location") or "" for s in j.get("secondaryLocations") or []]
        rows.append((snapshot, "ashby", company, str(j["id"]), j.get("title"),
                     " | ".join(x for x in locs if x), j.get("department"), j.get("employmentType"),
                     j.get("workplaceType"), j.get("isRemote"), j.get("publishedAt"), None, j.get("jobUrl"), now))
    return rows


PARSERS = {"greenhouse": (GREENHOUSE_URL, parse_greenhouse), "ashby": (ASHBY_URL, parse_ashby)}


def collect(config: dict, snapshot: dt.date, now: dt.datetime) -> tuple[list[tuple], list[str]]:
    rows, failed = [], []
    for source, (url, parser) in PARSERS.items():
        for entry in config.get(source, []):
            try:
                payload = http_json(url.format(board=entry["board"]))
            except (urllib.error.URLError, ValueError, TimeoutError) as exc:
                log.warning("skip %s/%s: %s", source, entry["board"], exc)
                failed.append(f"{source}/{entry['board']}")
                continue
            part = parser(entry["company"], payload, snapshot, now)
            log.info("%s/%s: %d postings", source, entry["board"], len(part))
            rows += part
    return rows, failed


def load(con: duckdb.DuckDBPyConnection, rows: list[tuple], snapshot: dt.date) -> int:
    con.execute(DDL)
    con.execute("delete from raw.job_postings where snapshot_date = ?", [snapshot])  # idempotent re-run
    if rows:
        con.executemany(f"insert into raw.job_postings values ({','.join('?' * len(COLUMNS))})", rows)
    return len(rows)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db", default=str(ROOT / "data" / "jobs.duckdb"))
    ap.add_argument("--config", default=str(ROOT / "config" / "companies.yml"))
    ap.add_argument("--snapshot-date", default=dt.date.today().isoformat())
    ap.add_argument("--fixture", help="load a JSON fixture instead of calling the APIs (used by CI)")
    ap.add_argument("--min-companies", type=int, default=5, help="fail if fewer companies returned data")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    snapshot = dt.date.fromisoformat(args.snapshot_date)
    now = dt.datetime.now(dt.UTC).replace(tzinfo=None)
    Path(args.db).parent.mkdir(parents=True, exist_ok=True)

    if args.fixture:
        data = json.loads(Path(args.fixture).read_text(encoding="utf8"))
        rows = [(snapshot, *r[1:13], now) for r in map(_fixture_row, data)]
        failed: list[str] = []
    else:
        config = yaml.safe_load(Path(args.config).read_text(encoding="utf8"))
        rows, failed = collect(config, snapshot, now)
        if len({r[2] for r in rows}) < args.min_companies:
            log.error("only %d companies returned data; refusing to load", len({r[2] for r in rows}))
            return 1

    with duckdb.connect(args.db) as con:
        n = load(con, rows, snapshot)
    log.info("loaded %d rows for %s (%d sources failed: %s)", n, snapshot, len(failed), failed)
    return 0


def _fixture_row(r: dict) -> tuple:
    return (None, r["source"], r["company"], r["job_id"], r["title"], r["location"], r.get("department"),
            r.get("employment_type"), r.get("workplace_type"), r.get("is_remote"), r.get("published_at"),
            r.get("updated_at"), r["url"])


if __name__ == "__main__":
    raise SystemExit(main())
