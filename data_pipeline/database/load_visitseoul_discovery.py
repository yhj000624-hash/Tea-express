
"""Apply the second reviewed Visit Seoul batch without overwriting prior DB."""

import re
import sqlite3
import unicodedata
from collections import defaultdict
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from data_pipeline.database.load_visitseoul_enrichment import (
    address_key, check_integrity, clean, counts, DATASETS, dump,
    phone_key, read_rows, valid_phone, valid_url,
)

BASE = Path(__file__).resolve().parents[1]
DB_DIR = BASE / "database"
RAW_DIR = BASE / "data" / "raw"
INPUT = DB_DIR / "tea_express_visitseoul_enriched.db"
OUTPUT = DB_DIR / "tea_express_visitseoul_completed.db"

# Explicit review decisions, not general automatic matching rules.
APPROVED = {
    "14148": ("반짝반짝빛나는", ("종로구", "인사동길", "28-1"),
              119, "traditional_tea_house"),
    "51451": ("편강 율 플래그십&티하우스", ("종로구", "북촌로5가길", "35-4"),
              None, "tea_experience_venue"),
    "25376": ("을지다방", ("중구", "을지로", "124-1"),
              None, "tea_house"),
}
REQUIRED = {("food", "14148"), ("food", "51451"),
            ("food", "25376"), ("attractions", "25376")}

# 13228 (신옛찻집) is held for identity review.
# 56666 (목멱산방 남산타워점), 56662 (수빙고서울) are excluded from tea-focused MVP.
CLASSIFICATIONS = {
    "4471": (122, "아름다운차박물관", "tea_experience_venue",
             "Tea exhibition, tea shop and tea blending experience described by Visit Seoul."),
    "49934": (186, "동양찻집 수락산점", "traditional_tea_house",
              "Visit Seoul describes signature ssanghwa tea and other traditional/herbal teas."),
    "14148": (119, "다인茶人", "traditional_tea_house",
              "Review: traditional tea-focused cafe. Same road address and public business phone; distinct names retained as source aliases."),
    "51451": (None, "편강 율 플래그십&티하우스", "tea_experience_venue",
              "Visit Seoul describes a tea tasting space within a beauty flagship."),
    "25376": (None, "을지다방", "tea_house",
              "Visit Seoul describes a historic dabang with signature ssanghwa tea; included under tea-focused MVP scope."),
}
BEFORE = {"tea_houses": 211, "place_sources": 237, "collection_logs": 237,
          "tea_house_details": 6, "detail_evidence": 150}


def name_key(value):
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", value or "").casefold())


def get_observations():
    rows = defaultdict(list)
    seen = set()
    for dataset in DATASETS:
        for record in read_rows(RAW_DIR / f"visitseoul_{dataset}.csv"):
            sid = clean(record.get("고유번호"))
            key = dataset, sid
            if clean(record.get("언어")) != "ko" or key not in REQUIRED:
                continue
            if key in seen:
                raise ValueError(f"Duplicate CSV key: {key}")
            seen.add(key)
            name, address, _, _ = APPROVED[sid]
            if clean(record.get("상호명")) != name or address_key(record.get("신주소")) != address:
                raise ValueError(f"Reviewed CSV identity changed: {key}")
            url = valid_url(record.get("콘텐츠URL"))
            if not url:
                raise ValueError(f"Missing content URL: {key}")
            raw_website = clean(record.get("웹사이트"))
            website = valid_url(raw_website)
            if raw_website and raw_website.startswith("www."):
                website = valid_url("https://" + raw_website)
            menu = clean(record.get("대표메뉴"))
            languages = clean(record.get("홈페이지 언어")) or ""
            rows[sid].append({
                "dataset": dataset, "name": name, "address": clean(record.get("신주소")),
                "jibun": clean(record.get("주소")), "url": url,
                "phone": valid_phone(record.get("전화번호")),
                "website_url": website, "raw_website": raw_website,
                "opening_hours": clean(record.get("운영시간")),
                "closed_days": clean(record.get("휴무일")),
                "menu": [x.strip() for x in menu.split(",") if x.strip()] if menu else None,
                "english_website": "yes" if "영어" in languages else None,
            })
    if seen != REQUIRED:
        raise ValueError(f"Missing reviewed CSV keys: {REQUIRED - seen}")
    return rows


def one_value(rows, field):
    values = {row[field] for row in rows if row[field] is not None}
    return next(iter(values)) if len(values) == 1 else None


def apply_review(conn, observations, now):
    run_id = str(uuid4())
    source_ids = {}
    canonical_ids = {}
    count = 0

    def add_evidence(tid, record_id, field, value, url, note):
        nonlocal count
        conn.execute("""
            INSERT INTO detail_evidence
                (tea_house_id, source_record_id, field_name, observed_value,
                 source_type, source_url, reference_note, checked_at)
            VALUES (?, ?, ?, ?, 'visitseoul', ?, ?, ?)
        """, (tid, record_id, field, dump(value) if isinstance(value, (list, dict)) else value,
              url, note, now))
        count += 1

    for sid, (name, address, tid, category) in APPROVED.items():
        rows = observations[sid]
        first = rows[0]
        phone = one_value(rows, "phone")
        website = one_value(rows, "website_url")

        if tid is not None:
            current = conn.execute("SELECT * FROM tea_houses WHERE tea_house_id=?", (tid,)).fetchone()
            if (not current or current["name_ko"] != "다인茶人"
                    or address_key(current["road_address"]) != address
                    or not phone or phone_key(current["phone"]) != phone_key(phone)
                    or current["category"] != "unknown"):
                raise ValueError("Reviewed link for 14148 no longer matches identity.")
            if website and not clean(current["website_url"]):
                conn.execute("UPDATE tea_houses SET website_url=?, updated_at=? WHERE tea_house_id=?",
                             (website, now, tid))
        else:
            # Stop rather than insert when an existing canonical identity could match.
            possible = [
                r["tea_house_id"] for r in conn.execute(
                    "SELECT tea_house_id,name_ko,road_address FROM tea_houses")
                if name_key(r["name_ko"]) == name_key(name)
                or address_key(r["road_address"]) == address
            ]
            if possible:
                raise ValueError(f"Possible duplicate for {sid}: {possible}")
            cur = conn.execute("""
                INSERT INTO tea_houses
                    (name_ko, road_address, jibun_address, phone, website_url,
                     district, category, business_status)
                VALUES (?, ?, ?, ?, ?, ?, 'unknown', 'unknown')
            """, (name, first["address"], first["jibun"], phone, website, address[0]))
            tid = cur.lastrowid

        canonical_ids[sid] = tid
        cur = conn.execute("""
            INSERT INTO place_sources
                (tea_house_id,provider,source_place_id,source_name,
                 source_address,source_phone,source_business_status,source_url,
                 source_website_url,first_collected_at,last_collected_at)
            VALUES (?, 'visitseoul', ?, ?, ?, ?, 'unknown', ?, ?, ?, ?)
        """, (tid, sid, name, first["address"], phone, first["url"], website, now, now))
        source_ids[sid] = cur.lastrowid
        conn.execute("""
            INSERT INTO collection_logs
                (source_record_id,search_keyword,search_region,collected_at,
                 collection_method,run_id)
            VALUES (?, 'tea house', ?, ?, 'csv_import', ?)
        """, (cur.lastrowid, address[0], now, run_id))

        seen = set()
        for row in rows:
            for field in ("phone", "website_url", "opening_hours", "closed_days", "menu", "english_website"):
                value = row[field]
                if value is None:
                    continue
                key = field, dump(value)
                if key in seen:
                    continue
                seen.add(key)
                note = ("Visit Seoul public CSV; dataset: " + DATASETS[row["dataset"]]
                        + "; import timestamp, not live business verification.")
                if field == "website_url" and row["raw_website"] != value:
                    note += " HTTPS scheme added to bare hostname; reachability not verified."
                add_evidence(tid, source_ids[sid], field, value, row["url"], note)

        if conn.execute("SELECT 1 FROM tea_house_details WHERE tea_house_id=?", (tid,)).fetchone():
            raise ValueError(f"Existing details require review: {tid}")

        def as_detail(field):
            values = list(dict.fromkeys(row[field] for row in rows if row[field]))
            return dump({"observations": [
                {"source_place_id": sid, "text": value} for value in values
            ]}) if values else None

        menu = list(dict.fromkeys(item for row in rows for item in (row["menu"] or [])))
        conn.execute("""
            INSERT INTO tea_house_details
                (tea_house_id,opening_hours,closed_days,menu,english_website,updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (tid, as_detail("opening_hours"), as_detail("closed_days"),
              dump(menu) if menu else None,
              "yes" if any(r["english_website"] == "yes" for r in rows) else "unknown", now))
        print(f"Linked or added: {name} | canonical ID {tid}")

    for sid, (expected_tid, expected_name, category, note) in CLASSIFICATIONS.items():
        expected_tid = expected_tid if expected_tid is not None else canonical_ids[sid]
        row = conn.execute("""
            SELECT t.tea_house_id, t.name_ko, t.category, s.source_record_id, s.source_url
            FROM tea_houses t JOIN place_sources s ON s.tea_house_id=t.tea_house_id
            WHERE s.provider='visitseoul' AND s.source_place_id=?
        """, (sid,)).fetchone()
        if (row is None or row["tea_house_id"] != expected_tid
                or row["name_ko"] != expected_name or row["category"] != "unknown"):
            raise ValueError(f"Classification identity/category mismatch: {sid}")
        conn.execute("UPDATE tea_houses SET category=?, updated_at=? WHERE tea_house_id=?",
                     (category, now, expected_tid))
        add_evidence(expected_tid, row["source_record_id"], "category", category, row["source_url"],
                     "Own semantic classification based on Visit Seoul page reviewed 2026-12-27. "
                     + note + " Timestamp records local import; not direct business confirmation.")
        print(f"Classified: {expected_name} | {category}")

    return count


def main():
    if OUTPUT.exists():
        raise FileExistsError(OUTPUT)
    if not INPUT.is_file():
        raise FileNotFoundError(INPUT)
    observations = get_observations()
    now = datetime.now(timezone.utc).isoformat()

    with TemporaryDirectory(dir=DB_DIR) as tmp:
        staged = Path(tmp) / "staged.db"
        with closing(sqlite3.connect(INPUT.resolve().as_uri() + "?mode=ro", uri=True)) as src:
            with closing(sqlite3.connect(staged)) as conn:
                src.backup(conn)
                conn.row_factory = sqlite3.Row
                conn.execute("PRAGMA foreign_keys=ON")
                with conn:
                    check_integrity(conn)
                    if counts(conn) != BEFORE:
                        raise ValueError(f"Unexpected input snapshot: {counts(conn)}")
                    added = apply_review(conn, observations, now)
                    actual = counts(conn)
                    expected = {"tea_houses": 213, "place_sources": 240,
                                "collection_logs": 240, "tea_house_details": 9,
                                "detail_evidence": 150 + added}
                    if actual != expected:
                        raise ValueError(f"Unexpected output counts: {actual}")
                    verified = conn.execute("""
                        SELECT COUNT(*) FROM tea_houses
                        WHERE category IN ('traditional_tea_house','tea_house',
                                           'specialty_tea_shop','tea_experience_venue')
                    """).fetchone()[0]
                    if verified != 12:
                        raise ValueError(f"Unexpected reviewed category count: {verified}")
                    check_integrity(conn)
        if OUTPUT.exists():
            raise FileExistsError(OUTPUT)
        staged.rename(OUTPUT)

    print("\n=== Visit Seoul Discovery Summary ===")
    for table, count in actual.items():
        print(f"{table}: {count}")
    print("New canonical tea houses: 2")
    print("Existing tea houses linked: 1")
    print("New semantic classifications: 5")
    print("Classified tea houses: 12")
    print("Held source IDs: 13228")
    print("Excluded source IDs: 56666, 56662")
    print("Integrity: ok")
    print("FK violations: []")
    print("API requests: 0")
    print("Database:", OUTPUT)


if __name__ == "__main__":
    main()
