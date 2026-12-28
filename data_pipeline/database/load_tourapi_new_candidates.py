import csv
import json
import sqlite3

from pathlib import Path
from contextlib import closing

from data_pipeline.database.load_tourapi_enrichment import (
    load_store,
    add_evidence,
    get_counts,
    now,
)

from data_pipeline.quality.build_tourapi_enrichment_stage import (
    normalize_phone,
    normalize_menu,
    normalize_availability,
    make_observation,
    get_item,
)

from data_pipeline.quality.build_tourapi_matching_review import (
    compare,
    extract_district,
)


ROOT = Path(__file__).resolve().parents[1]

DB_PATH = (
    ROOT / "database"
    / "tea_express_tourapi_enriched.db"
)

RAW_PATH = (
    ROOT / "data" / "raw"
    / "tourapi_enrichment_batch_01.json"
)

CANDIDATES_PATH = (
    ROOT / "data" / "processed"
    / "tourapi_seoul_cafe_tea_candidates_clean.csv"
)

REVIEW_PATH = (
    ROOT / "data" / "processed"
    / "tourapi_matching_review.csv"
)


APPROVED_NEW = {
    "4135915": {
        "category": "traditional_tea_house",
        "reason": "Traditional herbal tea and tea-centered cafe.",
    },
    "4156031": {
        "category": "traditional_tea_house",
        "reason": "Traditional Korean tea prepared on site.",
    },
    "2941249": {
        "category": "tea_house",
        "reason": "Specialty tea and tea-pairing desserts.",
    },
    "4095956": {
        "category": "tea_house",
        "reason": "Tea-focused milk tea and fruit tea brand.",
    },
}


def read_csv(path):

    with path.open(
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as f:

        return list(csv.DictReader(f))


def get_existing(conn, tea_house_id):

    row = conn.execute("""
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

    return dict(row)


def validate_new_candidate(conn, candidate):

    targets = conn.execute("""
        SELECT
            tea_house_id,
            name_ko,
            district,
            road_address,
            category
        FROM tea_houses
    """).fetchall()

    for target in targets:

        match_type, similarity = compare(
            candidate,
            dict(target)
        )

        if match_type:

            raise RuntimeError(
                f"Possible duplicate: "
                f"{candidate['name']} -> "
                f"{target['name_ko']}"
            )


def load_new_store(conn, raw_store, candidate):

    content_id = raw_store["source_place_id"]

    decision = APPROVED_NEW[content_id]

    validate_new_candidate(conn, candidate)

    common = get_item(raw_store, "detailCommon2")
    intro = get_item(raw_store, "detailIntro2")

    if (
        str(common["contentid"]) != content_id
        or str(intro["contentid"]) != content_id
    ):

        raise RuntimeError("Content ID mismatch")

    address = " ".join(
        value for value in [
            common.get("addr1"),
            common.get("addr2"),
        ] if value
    )

    if common.get("mapx") and common.get("mapy"):

        latitude = float(common["mapy"])
        longitude = float(common["mapx"])

    else:

        latitude = None
        longitude = None

    cursor = conn.execute("""
        INSERT INTO tea_houses (
            name_ko,
            road_address,
            latitude,
            longitude,
            district,
            category,
            business_status
        )
        VALUES (?, ?, ?, ?, ?, ?, 'unknown')
    """, (
        common["title"],
        address,
        latitude,
        longitude,
        extract_district(common["addr1"]),
        decision["category"],
    ))

    tea_house_id = cursor.lastrowid

    normalized = {
        "opening_hours": make_observation(
            content_id,
            intro.get("opentimefood")
        ),
        "closed_days": make_observation(
            content_id,
            intro.get("restdatefood")
        ),
        "menu": normalize_menu(
            intro.get("firstmenu"),
            intro.get("treatmenu")
        ),
        "parking_available": normalize_availability(
            intro.get("parkingfood")
        ),
        "reservation_available": normalize_availability(
            intro.get("reservationfood")
        ),
        "phone": normalize_phone(
            common.get("tel")
            or intro.get("infocenterfood")
        ),
    }

    staged = {
        "tea_house_id": tea_house_id,
        "source_place_id": content_id,
        "source_name": raw_store["name"],
        "existing": get_existing(conn, tea_house_id),
        "normalized": normalized,
        "source_details": raw_store["details"],
    }

    load_store(
        conn,
        staged,
        candidate,
        matches={content_id: tea_house_id},
        hours_review={tea_house_id: "missing_existing"},
    )

    source_record_id = conn.execute("""
        SELECT source_record_id
        FROM place_sources
        WHERE provider = 'tourapi'
          AND source_place_id = ?
    """, (content_id,)).fetchone()[0]

    add_evidence(
        conn,
        tea_house_id,
        source_record_id,
        "category",
        decision["category"],
        raw_store["details"]["detailCommon2"]["checked_at"],
        (
            f"Human-approved semantic review; "
            f"contentId={content_id}; "
            f"reviewed_at={now()}; "
            f"{decision['reason']}"
        )
    )

    print(
        f"NEW STORE: {tea_house_id} | "
        f"{common['title']} | {decision['category']}"
    )


def classify_tea_therapy(conn, raw_stores):

    tea_house_id = 115
    content_id = "2782690"

    source = conn.execute("""
        SELECT source_record_id, tea_house_id
        FROM place_sources
        WHERE provider = 'tourapi'
          AND source_place_id = ?
    """, (content_id,)).fetchone()

    if source is None or source["tea_house_id"] != tea_house_id:
        raise RuntimeError("Invalid Tea Therapy mapping")

    cursor = conn.execute("""
        UPDATE tea_houses
        SET category = 'tea_experience_venue',
            updated_at = ?
        WHERE tea_house_id = ?
          AND category = 'unknown'
    """, (now(), tea_house_id))

    if cursor.rowcount != 1:
        raise RuntimeError(
            "Tea Therapy category already changed"
        )

    raw_store = raw_stores[content_id]

    add_evidence(
        conn,
        tea_house_id,
        source["source_record_id"],
        "category",
        "tea_experience_venue",
        raw_store["details"]["detailCommon2"]["checked_at"],
        (
            "Human-approved semantic review; "
            "contentId=2782690; "
            f"reviewed_at={now()}; "
            "Personalized tea and tea classes."
        )
    )

    print("CLASSIFIED: 115 | Tea Therapy")


def main():

    with RAW_PATH.open("r", encoding="utf-8") as f:

        raw_stores = {
            row["source_place_id"]: row
            for row in json.load(f)
        }

    candidates = {
        row["source_place_id"]: row
        for row in read_csv(CANDIDATES_PATH)
    }

    unmatched = {
        row["tourapi_id"]
        for row in read_csv(REVIEW_PATH)
        if row["match_type"] == "unmatched"
    }

    if not set(APPROVED_NEW).issubset(unmatched):
        raise RuntimeError("Candidate review mismatch")

    uri = DB_PATH.resolve(strict=True).as_uri() + "?mode=rw"

    with closing(sqlite3.connect(uri, uri=True)) as conn:

        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("BEGIN IMMEDIATE")

        try:

            before = get_counts(conn)

            print("BEFORE:", before)

            for content_id in APPROVED_NEW:

                load_new_store(
                    conn,
                    raw_stores[content_id],
                    candidates[content_id]
                )

            classify_tea_therapy(conn, raw_stores)

            after = get_counts(conn)

            expected_increases = {
                "tea_houses": 4,
                "place_sources": 4,
                "collection_logs": 16,
                "tea_house_details": 4,
            }

            for table, expected in expected_increases.items():

                if after[table] - before[table] != expected:
                    raise RuntimeError(
                        f"Unexpected count: {table}"
                    )

            if conn.execute(
                "PRAGMA foreign_key_check"
            ).fetchall():

                raise RuntimeError("Foreign key violations")

            integrity = conn.execute(
                "PRAGMA integrity_check"
            ).fetchone()[0]

            if integrity != "ok":
                raise RuntimeError("Integrity check failed")

            classified = conn.execute("""
                SELECT COUNT(*)
                FROM tea_houses
                WHERE category IN (
                    'traditional_tea_house',
                    'tea_house',
                    'specialty_tea_shop',
                    'tea_experience_venue'
                )
            """).fetchone()[0]

            conn.commit()

            print("\nTRANSACTION COMMITTED")
            print("AFTER:", after)
            print("Classified tea houses:", classified)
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