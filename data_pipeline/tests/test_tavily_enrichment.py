"""Offline-only tests: no key, API or real database required."""
import argparse
import csv
import json
import sqlite3

import pytest

from data_pipeline.quality import tavily_enrichment as m


@pytest.fixture
def database(tmp_path):
    path = tmp_path / "source.db"
    with sqlite3.connect(path) as c:
        c.executescript("""
        CREATE TABLE tea_houses(tea_house_id INTEGER PRIMARY KEY,
          name_ko TEXT, road_address TEXT, category TEXT, phone TEXT, website_url TEXT);
        CREATE TABLE tea_house_details(tea_house_id INTEGER PRIMARY KEY REFERENCES tea_houses,
          opening_hours TEXT CHECK(opening_hours IS NULL OR json_valid(opening_hours)),
          closed_days TEXT CHECK(closed_days IS NULL OR json_valid(closed_days)),
          menu TEXT CHECK(menu IS NULL OR json_valid(menu)),
          price_min INTEGER, price_max INTEGER, currency TEXT,
          reservation_available TEXT NOT NULL DEFAULT 'unknown',
          parking_available TEXT NOT NULL DEFAULT 'unknown',
          english_menu TEXT NOT NULL DEFAULT 'unknown',
          english_speaking_staff TEXT NOT NULL DEFAULT 'unknown',
          english_tea_experience TEXT NOT NULL DEFAULT 'unknown',
          english_website TEXT NOT NULL DEFAULT 'unknown',
          updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
          CHECK(price_min IS NULL OR price_max IS NULL OR price_min <= price_max));
        CREATE TABLE place_sources(source_record_id INTEGER PRIMARY KEY);
        CREATE TABLE collection_logs(log_id INTEGER PRIMARY KEY);
        CREATE TABLE detail_evidence(evidence_id INTEGER PRIMARY KEY,
          tea_house_id INTEGER REFERENCES tea_houses, source_record_id INTEGER,
          field_name TEXT, observed_value TEXT, source_type TEXT, source_url TEXT,
          reference_note TEXT, checked_at TEXT);
        INSERT INTO tea_houses VALUES (1,'Fixture tea','서울 가상로 1','tea_house',NULL,NULL);
        INSERT INTO tea_houses VALUES (2,'Fixture candidate','서울 가상로 2','unknown',NULL,NULL);
        """)
    return path


def candidate(field, value, url="https://example.org/store"):
    return {"tea_house_id": 1, "name_ko": "Fixture tea", "road_address": "서울 가상로 1",
            "category": "tea_house", "field": field, "value": value,
            "source_url": url, "collected_at": "2026-01-01T00:00:00+00:00",
            "review_status": "approved", "source_type": "official_website",
            "review_note": "Synthetic test fixture; not a real source."}


def make_review(tmp_path, rows):
    path = tmp_path / "review.csv"
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=m.COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return path


def test_plan_prioritizes_classified(database):
    with m.ro(database) as c:
        found = m.targets(c, argparse.Namespace(ids=None, limit=1))
        assert found[0]["tea_house_id"] == 1
        with pytest.raises(sqlite3.OperationalError):
            c.execute("DELETE FROM tea_houses")


def test_unknown_and_false():
    assert m.missing("unknown")
    assert m.missing('{"observations":[]}')
    assert not m.missing("no")
    assert not m.missing(0)


def test_normalization():
    assert m.normalized("phone", "+82 2-1234-5678") == "0212345678"
    assert m.normalized("parking_available", "no") == "no"
    assert json.loads(m.normalized("menu", '["차","차"]')) == ["차"]
    with pytest.raises(ValueError):
        m.normalized("price_range", '{"min":9000,"max":1000,"currency":"KRW"}')
    assert not m.safe_url("https://map.kakao.com/example")
    with pytest.raises(ValueError):
        m.normalized("website_url", "https://www.instagram.com/")


def test_apply_preserves_original_and_hours(database, tmp_path):
    original_bytes = database.read_bytes()
    pending = candidate("phone", "0212345678")
    pending["review_status"] = "pending"
    rows = [candidate("opening_hours", "10:00~20:00"),
            candidate("opening_hours", "11:00~20:00", "https://example.org/other"),
            candidate("price_range", '{"min":5000,"max":9000,"currency":"KRW"}'),
            candidate("parking_available", "no"), pending]
    review = make_review(tmp_path, rows)
    out = tmp_path / "out.db"
    m.apply(argparse.Namespace(db=database, review=review, out=out))
    assert database.read_bytes() == original_bytes
    with m.ro(out) as c:
        detail = c.execute("SELECT * FROM tea_house_details WHERE tea_house_id=1").fetchone()
        obs = json.loads(detail["opening_hours"])["observations"]
        assert {o["text"] for o in obs} == {"10:00~20:00", "11:00~20:00"}
        assert detail["parking_available"] == "no"
        assert detail["price_min"] == 5000 and detail["price_max"] == 9000
        assert c.execute("SELECT phone FROM tea_houses WHERE tea_house_id=1").fetchone()[0] is None
        assert c.execute("SELECT COUNT(*) FROM detail_evidence").fetchone()[0] == 6


def test_conflicting_scalar_rejected(database, tmp_path):
    review = make_review(tmp_path, [candidate("parking_available", "yes"),
                                    candidate("parking_available", "no")])
    out = tmp_path / "not-created.db"
    with pytest.raises(ValueError, match="conflicting"):
        m.apply(argparse.Namespace(db=database, review=review, out=out))
    assert not out.exists()


def test_extraction_rejects_fabricated_citation(database, monkeypatch):
    with m.ro(database) as c:
        row = m.stores(c)[0]
    sources = [{"url": "https://example.org/store", "text": "Fixture tea 서울 가상로 1 매일 10:00~20:00"}]
    facts = [
        {"field": "opening_hours", "value": "매일 10:00~20:00",
         "source_url": sources[0]["url"], "support": "매일 10:00~20:00"},
        {"field": "parking_available", "value": "yes",
         "source_url": sources[0]["url"], "support": "주차 가능"},
        {"field": "phone", "value": "0212345678",
         "source_url": "https://example.org/fake", "support": "매일"},
    ]
    monkeypatch.setattr(m, "post", lambda *a, **k: {
        "candidates": [{"finishReason": "STOP", "content": {
            "parts": [{"text": json.dumps({"facts": facts})}]}}]})
    extracted = m.extract(row, sources, "unused", "fixture-model")
    assert extracted == [{"field": "opening_hours", "value": "매일 10:00~20:00",
                          "source_url": sources[0]["url"]}]
