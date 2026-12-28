import csv
import json
import re
import sqlite3

from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[1]

SOURCE_DB = ROOT / "database/tea_express_tourapi_enriched_v2.db"
TARGET_DB = ROOT / "database/tea_express_all_candidates_enriched.db"

RAW_DIR = ROOT / "data/raw"

PROVIDERS = (
    "sbiz_public_data",
    "seoul_license",
    "visitseoul",
    "tourapi",
)

DATASET_URLS = {
    "sbiz_public_data":
        "https://www.data.go.kr/data/15083033/fileData.do",
    "seoul_license":
        "https://data.seoul.go.kr/dataList/OA-23059/S/1/datasetView.do",
}

CHECKED_AT = datetime.now(timezone.utc).isoformat()

stats = Counter()


def missing(value):
    return value is None or str(value).strip().lower() in {
        "", "unknown", "null", "-", "***", "[]", "{}"
    }


def normalize_name(value):
    return re.sub(r"[\W_]+", "", value or "").casefold()


def normalize_phone(value):
    if missing(value):
        return None

    value = str(value).strip()

    if not re.fullmatch(r"[+\d\s().-]+", value):
        return None

    digits = re.sub(r"\D", "", value)

    if digits.startswith("82"):
        digits = "0" + digits[2:]

    if re.fullmatch(r"0\d{8,11}", digits):
        return digits

    return None


def normalize_website(value):
    if missing(value):
        return None

    value = str(value).strip()
    url = urlsplit(value)

    if url.scheme not in ("http", "https") or not url.netloc:
        return None

    if url.username or url.password:
        return None

    host = (url.hostname or "").lower()

    # 일반 플랫폼 메인 주소는 매장 홈페이지로 간주하지 않음
    generic_platforms = {
        "instagram.com", "www.instagram.com",
        "facebook.com", "www.facebook.com",
        "naver.com", "www.naver.com",
    }

    if host in generic_platforms and url.path in ("", "/"):
        return None

    if host in {
        "map.naver.com",
        "place.map.kakao.com",
        "maps.google.com",
    }:
        return None

    return value.rstrip("/")


def read_csv(path):
    for encoding in ("utf-8-sig", "cp949"):
        try:
            with path.open(encoding=encoding, newline="") as file:
                return list(csv.DictReader(file))
        except UnicodeDecodeError:
            continue

    raise ValueError(f"Unknown encoding: {path.name}")


def build_visitseoul_index():
    index = defaultdict(list)

    for path in RAW_DIR.rglob("*.csv"):
        if "visitseoul" not in path.name.lower():
            continue

        rows = read_csv(path)

        for row in rows:
            if row.get("언어", "").strip() != "ko":
                continue

            source_id = str(row.get("고유번호", "")).strip()

            if source_id:
                index[source_id].append((path.name, row))

        print(f"CSV loaded: {path.name} | {len(rows)} rows")

    return index


def source_url(source):
    return (
        source["source_url"]
        or DATASET_URLS.get(source["provider"])
    )


def add_evidence(conn, source, field, value, url, note):
    if not url:
        return

    result = conn.execute(
        """
        INSERT INTO detail_evidence (
            tea_house_id,
            source_record_id,
            field_name,
            observed_value,
            source_type,
            source_url,
            reference_note,
            checked_at
        )
        SELECT ?, ?, ?, ?, ?, ?, ?, ?
        WHERE NOT EXISTS (
            SELECT 1
            FROM detail_evidence
            WHERE source_record_id = ?
              AND field_name = ?
              AND observed_value = ?
        )
        """,
        (
            source["tea_house_id"],
            source["source_record_id"],
            field, value,
            source["provider"],
            url, note, CHECKED_AT,
            source["source_record_id"],
            field, value,
        ),
    )

    stats["evidence_added"] += result.rowcount


def backfill_contacts(conn, store, sources):
    fields = {
        "phone": ("source_phone", normalize_phone),
        "website_url": ("source_website_url", normalize_website),
    }

    for field, (source_field, normalizer) in fields.items():

        if not missing(store[field]):
            continue

        candidates = defaultdict(list)

        for source in sources:
            value = normalizer(source[source_field])
            url = source_url(source)

            if value and url:
                candidates[value].append(source)

        if len(candidates) > 1:
            stats[f"{field}_conflicts"] += 1
            continue

        if not candidates:
            continue

        value, matched_sources = next(iter(candidates.items()))

        conn.execute(
            f"""
            UPDATE tea_houses
            SET {field} = ?, updated_at = ?
            WHERE tea_house_id = ?
            """,
            (value, CHECKED_AT, store["tea_house_id"]),
        )

        for source in matched_sources:
            add_evidence(
                conn, source, field, value,
                source_url(source),
                "Backfilled from existing public source record; "
                "current operation and official ownership "
                "not independently verified.",
            )

        stats[field] += 1


def backfill_details(conn, store, sources, visit_index):
    fields = {
        "opening_hours": "운영시간",
        "closed_days": "휴무일",
    }

    store_id = store["tea_house_id"]

    detail = conn.execute(
        """
        SELECT opening_hours, closed_days
        FROM tea_house_details
        WHERE tea_house_id = ?
        """,
        (store_id,),
    ).fetchone()

    for field, csv_field in fields.items():

        if detail and not missing(detail[field]):
            continue

        observations = []
        evidence = []

        for source in sources:
            if source["provider"] != "visitseoul":
                continue

            source_id = str(source["source_place_id"])

            for filename, row in visit_index.get(source_id, []):
                # 기존 ID 연결 및 출처 매장명 일치 확인
                if normalize_name(row.get("상호명")) != (
                    normalize_name(source["source_name"])
                ):
                    continue

                value = row.get(csv_field)
                url = row.get("콘텐츠URL") or source_url(source)

                if missing(value) or not url:
                    continue

                value = value.strip()

                observation = {
                    "provider": "visitseoul",
                    "source_place_id": source_id,
                    "text": value,
                }

                if observation not in observations:
                    observations.append(observation)

                    evidence.append(
                        (source, value, url, filename)
                    )

        if not observations:
            continue

        conn.execute(
            """
            INSERT INTO tea_house_details (tea_house_id)
            VALUES (?)
            ON CONFLICT(tea_house_id) DO NOTHING
            """,
            (store_id,),
        )

        conn.execute(
            f"""
            UPDATE tea_house_details
            SET {field} = ?, updated_at = ?
            WHERE tea_house_id = ?
            """,
            (
                json.dumps(
                    {"observations": observations},
                    ensure_ascii=False,
                ),
                CHECKED_AT,
                store_id,
            ),
        )

        for source, value, url, filename in evidence:
            add_evidence(
                conn, source, field, value, url,
                f"Extracted from existing public CSV: {filename}",
            )

        if len({item["text"] for item in observations}) > 1:
            stats[f"{field}_multiple_observations"] += 1

        stats[field] += 1


def main():
    if not SOURCE_DB.is_file():
        raise FileNotFoundError(SOURCE_DB)

    if TARGET_DB.exists():
        raise FileExistsError(TARGET_DB)

    visit_index = build_visitseoul_index()

    TARGET_DB.touch(exist_ok=False)

    try:
        with closing(sqlite3.connect(
            SOURCE_DB.as_uri() + "?mode=ro", uri=True
        )) as original:
            with closing(sqlite3.connect(TARGET_DB)) as target:
                original.backup(target)

        with closing(sqlite3.connect(TARGET_DB)) as conn:
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON")
            conn.execute("BEGIN")

            stores = conn.execute(
                "SELECT * FROM tea_houses"
            ).fetchall()

            print("\nTarget stores:", len(stores))

            for store in stores:
                sources = conn.execute(
                    """
                    SELECT *
                    FROM place_sources
                    WHERE tea_house_id = ?
                      AND provider IN (?, ?, ?, ?)
                    """,
                    (store["tea_house_id"], *PROVIDERS),
                ).fetchall()

                backfill_contacts(conn, store, sources)
                backfill_details(
                    conn, store, sources, visit_index
                )

            integrity = conn.execute(
                "PRAGMA integrity_check"
            ).fetchone()[0]

            violations = conn.execute(
                "PRAGMA foreign_key_check"
            ).fetchall()

            if integrity != "ok" or violations:
                raise RuntimeError("Database validation failed")

            conn.commit()

            print("\nBACKFILL SUMMARY")
            print("=" * 60)

            for field in (
                "phone",
                "website_url",
                "opening_hours",
                "closed_days",
                "phone_conflicts",
                "website_url_conflicts",
                "opening_hours_multiple_observations",
                "closed_days_multiple_observations",
                "evidence_added",
            ):
                print(f"{field:38}: {stats[field]}")

            print("Integrity check:", integrity)
            print("Foreign key violations:", len(violations))
            print("Original database modified: NO")
            print("API requests: 0")
            print("Output:", TARGET_DB)

    except Exception:
        TARGET_DB.unlink(missing_ok=True)
        raise


if __name__ == "__main__":
    main()