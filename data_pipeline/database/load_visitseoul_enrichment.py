"""Load reviewed Visit Seoul public CSV observations into a new SQLite DB."""

import csv
import json
import re
import sqlite3
import unicodedata
from collections import defaultdict
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlparse
from uuid import uuid4

BASE = Path(__file__).resolve().parents[1]
DB_DIR = BASE / "database"
RAW_DIR = BASE / "data" / "raw"
SOURCE = DB_DIR / "tea_express_enriched.db"
OUTPUT = DB_DIR / "tea_express_visitseoul_enriched.db"
SCHEMA = BASE / "schema" / "schema.sql"

DATASETS = {
    "food": "https://data.seoul.go.kr/dataList/OA-21054/S/1/datasetView.do",
    "attractions": "https://data.seoul.go.kr/dataList/OA-21050/S/1/datasetView.do",
}

# Reviewed links: dataset, public record ID -> canonical ID, expected source name.
LINKS = {
    ("food", "10878"): (74, "경인미술관 전통다원"),
    ("food", "13755"): (79, "지대방"),
    ("food", "13252"): (68, "차마시는뜰"),
    ("food", "49047"): (90, "오설록 티하우스 북촌점"),
    ("food", "49934"): (186, "동양찻집 수락산점"),
    ("food", "51499"): (68, "차마시는뜰 차뜰"),
    ("attractions", "13755"): (79, "지대방"),
    ("attractions", "4471"): (122, "아름다운 차박물관"),
}

EXPECTED = {
    74: ("전통다원", "종로구", "인사동10길", "11-4"),
    79: ("지대방", "종로구", "인사동길", "33"),
    68: ("차마시는뜰", "종로구", "북촌로11나길", "26"),
    90: ("오설록티하우스북촌점", "종로구", "북촌로", "45"),
    186: ("동양찻집 수락산점", "노원구", "동일로", "1642"),
    122: ("아름다운차박물관", "종로구", "인사동길", "19-11"),
}

TABLES = (
    "tea_houses", "place_sources", "collection_logs",
    "tea_house_details", "detail_evidence",
)
BEFORE = dict(zip(TABLES, (211, 230, 230, 0, 131)))


def clean(value):
    value = (value or "").strip()
    return value or None


def valid_phone(value):
    value = clean(value)
    if not value or not re.fullmatch(r"[+0-9() .-]+", value):
        return None
    digits = re.sub(r"\D", "", value)
    return value if 9 <= len(digits) <= 13 else None


def phone_key(value):
    digits = re.sub(r"\D", "", value or "")
    return "0" + digits[2:] if digits.startswith("82") else digits


def valid_url(value):
    value = clean(value)
    if not value:
        return None
    parsed = urlparse(value)
    return value if parsed.scheme in ("http", "https") and parsed.netloc else None


def address_key(value):
    value = unicodedata.normalize("NFKC", value or "")
    district = re.search(r"(?:^|\s)([가-힣]+구)(?=\s|$)", value)
    road = re.search(r"([\w.-]+(?:로|길))\s*(\d+(?:-\d+)?)(?![\d-])", value)
    return (district.group(1), road.group(1), road.group(2)) if district and road else None


def read_rows(path):
    for encoding in ("utf-8-sig", "cp949"):
        try:
            with path.open(encoding=encoding, newline="") as file:
                reader = csv.DictReader(file)
                rows = list(reader)
                required = {"고유번호", "언어", "상호명", "신주소", "콘텐츠URL"}
                if not required.issubset(reader.fieldnames or []):
                    raise ValueError(f"Unexpected columns: {path}")
                return rows
        except UnicodeDecodeError:
            continue
    raise ValueError(f"Unsupported encoding: {path}")


def load_reviewed_rows():
    result = []
    seen = set()
    for dataset in DATASETS:
        for row in read_rows(RAW_DIR / f"visitseoul_{dataset}.csv"):
            sid = clean(row.get("고유번호"))
            key = dataset, sid
            if row.get("언어", "").strip() != "ko" or key not in LINKS:
                continue
            if key in seen:
                raise ValueError(f"Duplicate reviewed row: {key}")
            seen.add(key)
            tid, expected_name = LINKS[key]
            if clean(row.get("상호명")) != expected_name:
                raise ValueError(f"Source name changed: {key}")
            if address_key(row.get("신주소")) != EXPECTED[tid][1:]:
                raise ValueError(f"Source address changed: {key}")
            content_url = valid_url(row.get("콘텐츠URL"))
            if not content_url:
                raise ValueError(f"Missing content URL: {key}")
            menu = clean(row.get("대표메뉴"))
            # Source 13252 contains a building description, not a menu.
            if sid == "13252":
                menu = None
            if menu:
                menu = [part.strip() for part in menu.split(",") if part.strip()]
            languages = clean(row.get("홈페이지 언어")) or ""
            english = "yes" if "영어" in languages or "english" in languages.casefold() else None
            result.append({
                "dataset": dataset, "sid": sid, "tid": tid,
                "name": expected_name, "address": clean(row.get("신주소")),
                "url": content_url,
                "phone": valid_phone(row.get("전화번호")),
                "website_url": valid_url(row.get("웹사이트")),
                "opening_hours": clean(row.get("운영시간")),
                "closed_days": clean(row.get("휴무일")),
                "menu": menu,
                "english_website": english,
            })
    if seen != set(LINKS):
        raise ValueError(f"Missing reviewed rows: {set(LINKS) - seen}")
    return result


def counts(conn):
    return {table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in TABLES}


def check_integrity(conn):
    if [r[0] for r in conn.execute("PRAGMA integrity_check")] != ["ok"]:
        raise ValueError("Integrity check failed.")
    if conn.execute("PRAGMA foreign_key_check").fetchall():
        raise ValueError("Foreign key violations found.")


def copy_tables(src, dest):
    for table in TABLES:
        old = [r[1] for r in src.execute(f"PRAGMA table_info({table})")]
        new = [r[1] for r in dest.execute(f"PRAGMA table_info({table})")]
        if not old or set(old) != set(new):
            raise ValueError(f"Column mismatch in {table}")
        cols = ", ".join(f'"{c}"' for c in old)
        marks = ", ".join("?" for _ in old)
        dest.executemany(f"INSERT INTO {table} ({cols}) VALUES ({marks})",
                         src.execute(f"SELECT {cols} FROM {table}"))


def dump(value):
    return json.dumps(value, ensure_ascii=False)


def save_enrichment(conn, rows, timestamp, run_id):
    by_source = defaultdict(list)
    by_house = defaultdict(list)
    for row in rows:
        by_source[row["sid"]].append(row)
        by_house[row["tid"]].append(row)

    if len(by_source) != 7 or len(by_house) != 6:
        raise ValueError("Unexpected reviewed identity counts.")

    existing = {}
    for tid, (name, district, road, number) in EXPECTED.items():
        rec = conn.execute("SELECT * FROM tea_houses WHERE tea_house_id = ?", (tid,)).fetchone()
        if rec is None or rec["name_ko"] != name or address_key(rec["road_address"]) != (district, road, number):
            raise ValueError(f"Canonical identity changed: {tid}")
        existing[tid] = rec

    evidence_count = 0
    evidence_seen = set()
    source_ids = {}

    def evidence(row, field, value):
        nonlocal evidence_count
        if value is None:
            return
        observed = dump(value) if isinstance(value, (list, dict)) else value
        key = (row["sid"], field, observed)
        if key in evidence_seen:
            return
        evidence_seen.add(key)
        note = (
            "Visit Seoul public CSV; dataset: " + DATASETS[row["dataset"]]
            + "; source record ID: " + row["sid"]
            + "; checked_at is local import time, not merchant verification time."
        )
        conn.execute("""
            INSERT INTO detail_evidence
                (tea_house_id, source_record_id, field_name, observed_value,
                 source_type, source_url, reference_note, checked_at)
            VALUES (?, ?, ?, ?, 'visitseoul', ?, ?, ?)
        """, (row["tid"], source_ids[row["sid"]], field, observed,
              row["url"], note, timestamp))
        evidence_count += 1

    # One provider record per public ID, including IDs appearing in both files.
    for sid, observations in by_source.items():
        if len({r["tid"] for r in observations}) != 1:
            raise ValueError(f"Source ID linked to different stores: {sid}")
        first = observations[0]
        if len({r["name"] for r in observations}) != 1:
            raise ValueError(f"Conflicting source names: {sid}")

        def one_value(field):
            values = {r[field] for r in observations if r[field]}
            return next(iter(values)) if len(values) == 1 else None

        cursor = conn.execute("""
            INSERT INTO place_sources
                (tea_house_id, provider, source_place_id, source_name,
                 source_address, source_phone, source_business_status,
                 source_url, source_website_url, first_collected_at, last_collected_at)
            VALUES (?, 'visitseoul', ?, ?, ?, ?, 'unknown', ?, ?, ?, ?)
        """, (first["tid"], sid, first["name"], first["address"],
              one_value("phone"), first["url"], one_value("website_url"),
              timestamp, timestamp))
        source_ids[sid] = cursor.lastrowid

        conn.execute("""
            INSERT INTO collection_logs
                (source_record_id, search_keyword, search_region,
                 collected_at, collection_method, run_id)
            VALUES (?, 'tea house', ?, ?, 'csv_import', ?)
        """, (cursor.lastrowid, EXPECTED[first["tid"]][1], timestamp, run_id))

        for row in observations:
            for field in ("phone", "website_url", "opening_hours", "closed_days", "menu", "english_website"):
                evidence(row, field, row[field])

    conflicts = []
    for tid, observations in by_house.items():
        current = existing[tid]

        def fill_missing(field):
            old = clean(current[field])
            values = list(dict.fromkeys(r[field] for r in observations if r[field]))
            normalize = phone_key if field == "phone" else lambda x: x.rstrip("/")
            distinct = {normalize(v) for v in values}
            if old:
                if any(normalize(v) != normalize(old) for v in values):
                    conflicts.append((tid, field))
                return None
            if len(distinct) == 1:
                return values[0]
            if len(distinct) > 1:
                conflicts.append((tid, field))
            return None

        new_phone = fill_missing("phone")
        new_website = fill_missing("website_url")
        if new_phone or new_website:
            conn.execute("""
                UPDATE tea_houses SET phone = COALESCE(?, phone),
                    website_url = COALESCE(?, website_url), updated_at = ?
                WHERE tea_house_id = ?
            """, (new_phone, new_website, timestamp, tid))

        def detail_observations(field):
            values = []
            seen = set()
            for row in observations:
                value = row[field]
                if value is None:
                    continue
                key = row["sid"], dump(value)
                if key not in seen:
                    seen.add(key)
                    values.append({"source_place_id": row["sid"], "text": value})
            return dump({"observations": values}) if values else None

        menu = list(dict.fromkeys(item for row in observations for item in (row["menu"] or [])))
        english = "yes" if any(r["english_website"] == "yes" for r in observations) else "unknown"

        conn.execute("""
            INSERT INTO tea_house_details
                (tea_house_id, opening_hours, closed_days, menu, english_website, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (tid, detail_observations("opening_hours"),
              detail_observations("closed_days"), dump(menu) if menu else None,
              english, timestamp))

        print(f"Enriched: {current['name_ko']} | ID {tid}")

    return evidence_count, conflicts


def main():
    if OUTPUT.exists():
        raise FileExistsError(f"Destination already exists: {OUTPUT}")
    if not SOURCE.is_file():
        raise FileNotFoundError(SOURCE)

    rows = load_reviewed_rows()
    timestamp = datetime.now(timezone.utc).isoformat()
    run_id = str(uuid4())

    with TemporaryDirectory(dir=DB_DIR) as tmp:
        staged = Path(tmp) / "staged.db"
        with closing(sqlite3.connect(SOURCE.resolve().as_uri() + "?mode=ro", uri=True)) as src:
            src.execute("PRAGMA foreign_keys = ON")
            with closing(sqlite3.connect(staged)) as conn:
                conn.row_factory = sqlite3.Row
                conn.execute("PRAGMA foreign_keys = ON")
                conn.executescript(SCHEMA.read_text(encoding="utf-8-sig"))

                with conn:
                    src.execute("BEGIN")
                    check_integrity(src)
                    if counts(src) != BEFORE:
                        raise ValueError(f"Unexpected input snapshot: {counts(src)}")
                    copy_tables(src, conn)
                    if counts(conn) != BEFORE:
                        raise ValueError("Copy verification failed.")
                    added, conflicts = save_enrichment(conn, rows, timestamp, run_id)
                    expected = dict(zip(TABLES, (211, 237, 237, 6, 131 + added)))
                    actual = counts(conn)
                    if actual != expected:
                        raise ValueError(f"Unexpected output counts: {actual}")
                    check_integrity(conn)

        # Publish only after successful validation and commit.
        if OUTPUT.exists():
            raise FileExistsError(OUTPUT)
        staged.rename(OUTPUT)

    print("\n=== Visit Seoul Enrichment Summary ===")
    print("Approved CSV observations:", len(rows))
    print("Unique Visit Seoul source IDs: 7")
    print("Enriched tea houses: 6")
    for table, count in actual.items():
        print(f"{table}: {count}")
    print("New field evidence:", added)
    print("Fields with conflicts (existing values retained or left null):", conflicts)
    print("Integrity: ok")
    print("FK violations: []")
    print("New semantic classifications: 0")
    print("API requests: 0")
    print("Database:", OUTPUT)


if __name__ == "__main__":
    main()
