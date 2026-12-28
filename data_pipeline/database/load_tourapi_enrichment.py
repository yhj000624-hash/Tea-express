import csv
import json
import re
import sqlite3

from pathlib import Path
from contextlib import closing
from datetime import datetime, timezone


ROOT = Path(__file__).resolve().parents[1]

DB_PATH = (
    ROOT / "database" / "tea_express_tourapi_enriched.db"
)

STAGE_PATH = (
    ROOT / "data" / "processed"
    / "tourapi_enrichment_stage_batch_01.json"
)

CANDIDATES_PATH = (
    ROOT / "data" / "processed"
    / "tourapi_seoul_cafe_tea_candidates_clean.csv"
)

SOURCE_URL = (
    "https://www.data.go.kr/data/15101578/openapi.do"
)

RUN_ID = "tourapi_enrichment_batch_01"

MATCHES = {
    "1063408": 83,
    "3446417": 90,
    "2718865": 241,
    "1945693": 74,
    "2782690": 115,
    "3567063": 240,
}

TABLES = [
    "tea_houses",
    "place_sources",
    "collection_logs",
    "tea_house_details",
    "detail_evidence",
]

HOURS_REVIEW = {
    83: "missing_existing",
    90: "consistent",
    241: "consistent",
    74: "conflict",
    115: "missing_existing",
    240: "conflict",
}


def as_json(value):

    return json.dumps(value, ensure_ascii=False)


def now():

    return datetime.now(timezone.utc).isoformat()


def get_counts(conn):

    return {
        table: conn.execute(
            f'SELECT COUNT(*) FROM "{table}"'
        ).fetchone()[0]
        for table in TABLES
    }


def merge_observations(existing, new):

    data = (
        json.loads(existing)
        if existing
        else {"observations": []}
    )

    if new and new not in data["observations"]:
        data["observations"].append(new)

    return as_json(data) if data["observations"] else None


def merge_menu(existing, new):

    old_menu = json.loads(existing) if existing else []

    merged = list(dict.fromkeys(old_menu + new))

    return as_json(merged) if merged else None


def merge_availability(existing, new):

    existing = existing or "unknown"

    if existing == "unknown":
        return new or "unknown"

    return existing


def add_evidence(
    conn,
    tea_house_id,
    source_record_id,
    field,
    value,
    checked_at,
    reference_note,
):

    if value is None or not str(value).strip():
        return

    conn.execute("""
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
        VALUES (?, ?, ?, ?, 'tourapi', ?, ?, ?)
    """, (
        tea_house_id,
        source_record_id,
        field,
        str(value),
        SOURCE_URL,
        reference_note,
        checked_at,
    ))


def add_collection_log(
    conn, source_record_id, keyword,
    collected_at, run_id
):

    conn.execute("""
        INSERT INTO collection_logs (
            source_record_id,
            search_keyword,
            search_region,
            collected_at,
            collection_method,
            run_id
        )
        VALUES (?, ?, '서울', ?, 'api', ?)
    """, (
        source_record_id,
        keyword,
        collected_at,
        run_id,
    ))


def load_store(
    conn,
    store,
    candidate,
    matches=None,
    hours_review=None,
):

    if matches is None:
        matches = MATCHES

    if hours_review is None:
        hours_review = HOURS_REVIEW

    tea_house_id = store["tea_house_id"]
    content_id = store["source_place_id"]

    if matches.get(content_id) != tea_house_id:
        raise RuntimeError("Unexpected matching pair")

    normalized = store["normalized"]
    details = store["source_details"]

    common = details["detailCommon2"]["items"][0]
    intro = details["detailIntro2"]["items"][0]

    existing = conn.execute("""
        SELECT
            t.name_ko,
            t.category,
            t.phone,
            d.opening_hours,
            d.closed_days,
            d.menu,
            d.parking_available,
            d.reservation_available
        FROM tea_houses AS t
        LEFT JOIN tea_house_details AS d
            ON t.tea_house_id = d.tea_house_id
        WHERE t.tea_house_id = ?
    """, (tea_house_id,)).fetchone()

    if existing is None or dict(existing) != store["existing"]:
        raise RuntimeError("Existing DB changed after staging")

    if conn.execute("""
        SELECT 1
        FROM place_sources
        WHERE provider = 'tourapi'
          AND source_place_id = ?
    """, (content_id,)).fetchone():

        raise RuntimeError("TourAPI source already loaded")

    first_collected = candidate["collected_at"]

    last_collected = max(
        d["checked_at"] for d in details.values()
    )

    raw_phone = (
        common.get("tel")
        or intro.get("infocenterfood")
        or None
    )

    if common.get("mapx") and common.get("mapy"):
        latitude = float(common["mapy"])
        longitude = float(common["mapx"])
    else:
        latitude = None
        longitude = None

    cursor = conn.execute("""
        INSERT INTO place_sources (
            tea_house_id,
            provider,
            source_place_id,
            source_name,
            source_address,
            source_latitude,
            source_longitude,
            source_phone,
            source_category,
            source_url,
            first_collected_at,
            last_collected_at
        )
        VALUES (?, 'tourapi', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        tea_house_id,
        content_id,
        common["title"],
        " ".join(
            value for value in [
                common.get("addr1"),
                common.get("addr2"),
            ] if value
        ),
        latitude,
        longitude,
        raw_phone,
        common["lclsSystm3"],
        SOURCE_URL,
        first_collected,
        last_collected,
    ))

    source_record_id = cursor.lastrowid

    add_collection_log(
        conn,
        source_record_id,
        "FD05",
        first_collected,
        "tourapi_seoul_cafe_tea_collection"
    )

    for endpoint, detail in details.items():

        add_collection_log(
            conn,
            source_record_id,
            endpoint,
            detail["checked_at"],
            RUN_ID
        )

    opening_hours = merge_observations(
        existing["opening_hours"],
        normalized["opening_hours"]
    )

    closed_days = merge_observations(
        existing["closed_days"],
        normalized["closed_days"]
    )

    menu = merge_menu(
        existing["menu"],
        normalized["menu"]
    )

    parking = merge_availability(
        existing["parking_available"],
        normalized["parking_available"]
    )

    reservation = merge_availability(
        existing["reservation_available"],
        normalized["reservation_available"]
    )

    conn.execute("""
        INSERT INTO tea_house_details (
            tea_house_id,
            opening_hours,
            closed_days,
            menu,
            parking_available,
            reservation_available,
            updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(tea_house_id) DO UPDATE SET
            opening_hours = excluded.opening_hours,
            closed_days = excluded.closed_days,
            menu = excluded.menu,
            parking_available = excluded.parking_available,
            reservation_available = excluded.reservation_available,
            updated_at = excluded.updated_at
    """, (
        tea_house_id,
        opening_hours,
        closed_days,
        menu,
        parking,
        reservation,
        now(),
    ))

    existing_phone = existing["phone"]
    new_phone = normalized["phone"]

    phone_conflict = bool(
        existing_phone
        and new_phone
        and re.sub(r"\D", "", existing_phone) != new_phone
    )

    if not existing_phone and new_phone:

        conn.execute("""
            UPDATE tea_houses
            SET phone = ?, updated_at = ?
            WHERE tea_house_id = ?
        """, (new_phone, now(), tea_house_id))

    intro_checked = details["detailIntro2"]["checked_at"]

    evidence_fields = [
        (
            "opening_hours",
            intro.get("opentimefood"),
            f"review_status={hours_review[tea_house_id]}"
        ),
        ("closed_days", intro.get("restdatefood"), ""),
        ("menu", intro.get("firstmenu"), "firstmenu"),
        ("menu", intro.get("treatmenu"), "treatmenu"),
        ("parking_available", intro.get("parkingfood"), ""),
        ("reservation_available", intro.get("reservationfood"), ""),
    ]

    for field, value, note in evidence_fields:

        add_evidence(
            conn,
            tea_house_id,
            source_record_id,
            field,
            value,
            intro_checked,
            (
                f"detailIntro2; contentId={content_id}; "
                f"source_modifiedtime={common.get('modifiedtime')}; "
                f"{note}"
            )
        )

    phone_endpoint = (
        "detailCommon2"
        if common.get("tel")
        else "detailIntro2"
    )

    add_evidence(
        conn,
        tea_house_id,
        source_record_id,
        "phone",
        raw_phone,
        details[phone_endpoint]["checked_at"],
        (
            f"{phone_endpoint}; contentId={content_id}; "
            f"review_status={'conflict' if phone_conflict else 'observed'}"
        )
    )

    print(
        f"Loaded: {tea_house_id} | {store['source_name']}"
    )

    if hours_review[tea_house_id] == "conflict":
        print("  Opening hours conflict: preserved")

    if phone_conflict:
        print("  Phone conflict: preserved")


def main():

    with STAGE_PATH.open("r", encoding="utf-8") as f:
        stores = json.load(f)

    with CANDIDATES_PATH.open(
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as f:

        candidates = {
            row["source_place_id"]: row
            for row in csv.DictReader(f)
        }

    if len(stores) != 6:
        raise RuntimeError("Incorrect batch size")

    if {
        row["source_place_id"]: row["tea_house_id"]
        for row in stores
    } != MATCHES:

        raise RuntimeError("Unexpected batch mapping")

    uri = DB_PATH.resolve(strict=True).as_uri() + "?mode=rw"

    with closing(sqlite3.connect(uri, uri=True)) as conn:

        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")

        conn.execute("BEGIN IMMEDIATE")

        try:

            before = get_counts(conn)

            print("BEFORE:", before)

            for store in stores:

                content_id = store["source_place_id"]

                load_store(
                    conn,
                    store,
                    candidates[content_id]
                )

            after = get_counts(conn)

            if after["tea_houses"] != before["tea_houses"]:
                raise RuntimeError("Unexpected new stores")

            if (
                after["place_sources"]
                != before["place_sources"] + 6
            ):
                raise RuntimeError("Unexpected source count")

            if conn.execute(
                "PRAGMA foreign_key_check"
            ).fetchall():

                raise RuntimeError("Foreign key violations")

            integrity = conn.execute(
                "PRAGMA integrity_check"
            ).fetchone()[0]

            if integrity != "ok":
                raise RuntimeError("Integrity check failed")

            conn.commit()

            print("\nTRANSACTION COMMITTED")
            print("AFTER:", after)
            print("Integrity check: ok")
            print("Foreign key violations: 0")

        except Exception:

            conn.rollback()
            print("TRANSACTION ROLLED BACK")
            raise

    print("Original database modified: NO")
    print("API requests: 0")


if __name__ == "__main__":
    main()