import datetime as dt
import json
from pathlib import Path

import duckdb

from ingestion import extract

NOW = dt.datetime(2026, 12, 13, 6, 0)
DAY = dt.date(2026, 12, 13)


def test_parse_greenhouse_maps_fields():
    payload = {"jobs": [{"id": 7, "title": "Data Engineer", "location": {"name": "Berlin"},
                         "absolute_url": "https://x/7", "first_published": "2026-12-01T00:00:00Z", "updated_at": None}]}
    (row,) = extract.parse_greenhouse("acme", payload, DAY, NOW)
    assert row[:5] == (DAY, "greenhouse", "acme", "7", "Data Engineer")
    assert row[5] == "Berlin" and row[12] == "https://x/7" and len(row) == len(extract.COLUMNS)


def test_parse_ashby_joins_secondary_locations():
    payload = {"jobs": [{"id": "a", "title": "AI Engineer", "location": "Dublin",
                         "secondaryLocations": [{"location": "Munich"}], "department": "Eng", "isRemote": False,
                         "jobUrl": "https://y/a", "publishedAt": "2026-12-01"}]}
    (row,) = extract.parse_ashby("globex", payload, DAY, NOW)
    assert row[5] == "Dublin | Munich" and row[6] == "Eng" and len(row) == len(extract.COLUMNS)


def test_load_is_idempotent_per_snapshot(tmp_path):
    rows = extract.parse_greenhouse("acme", {"jobs": [{"id": 1, "title": "t", "location": {"name": "x"},
                                                       "absolute_url": "u"}]}, DAY, NOW)
    with duckdb.connect(str(tmp_path / "t.duckdb")) as con:
        extract.load(con, rows, DAY)
        extract.load(con, rows, DAY)  # re-run same day must not duplicate
        assert con.execute("select count(*) from raw.job_postings").fetchone()[0] == 1
        extract.load(con, rows, DAY + dt.timedelta(days=1))  # new day keeps history
        assert con.execute("select count(*) from raw.job_postings").fetchone()[0] == 2


def test_fixture_files_are_valid_json():
    for name in ("snapshot_a", "snapshot_b"):
        data = json.loads(Path(f"tests/fixtures/{name}.json").read_text(encoding="utf8"))
        assert data and {"source", "company", "job_id", "title", "location", "url"} <= set(data[0])
