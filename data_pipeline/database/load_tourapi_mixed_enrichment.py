import csv
import json
import re
import sqlite3

from pathlib import Path
from contextlib import closing

from data_pipeline.database.load_tourapi_enrichment import (
    add_evidence,
    add_collection_log,
    merge_observations,
    merge_availability,
    get_counts,
    now,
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

STAGE_PATH = (
    ROOT / "data" / "processed"
    / "tourapi_mixed_enrichment_stage_batch_02.json"
)

CANDIDATES_PATH = (
    ROOT / "data" / "processed"
    / "tourapi_seoul_extended_candidates.csv"
)

SOURCE_URL = (
    "https://www.data.go.kr/data/15101578/openapi.do"
)

EXPECTED_IDS = {
    "130648",
    "4012699",
    "4027247",
    "2969267",
    "4011381",
}


def get_existing(conn, tea_house_id):

    row = conn.execute("""
        SELECT
            t.tea_house_id,
            t.category,
            t.phone,
            d.opening_hours,
            d.closed_days,
            d.parking_available
        FROM tea_houses AS t
        LEFT JOIN tea_house_details AS d
            ON t.tea_house_id = d.tea_house_id
        WHERE t.tea_house_id = ?
    """, (tea_house_id,)).fetchone()

    if row is None:
        raise RuntimeError("Missing canonical store")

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

        match_type, _ = compare(
            candidate,
            dict(target)
        )

        if match_type:

            raise RuntimeError(
                f"Possible duplicate: {target['name_ko']}"
            )


def load_store(conn, store, candidate):

    content_id = store["source_place_id"]
    decision = store["decision"]
    action = decision["action"]
    scope = decision["scope"]

    normalized = store["normalized"]
    details = store["source_details"]

    common = details["detailCommon2"]["items"][0]

    if str(common["contentid"]) != content_id:
        raise RuntimeError("Content ID mismatch")

    if conn.execute("""
        SELECT 1
        FROM place_sources
        WHERE provider = 'tourapi'
          AND source_place_id = ?
    """, (content_id,)).fetchone():

        raise RuntimeError("TourAPI source already loaded")

    if common.get("mapx") and common.get("mapy"):

        latitude = float(common["mapy"])
        longitude = float(common["mapx"])

    else:

        latitude = None
        longitude = None

    address = " ".join(
        value for value in [
            common.get("addr1"),
            common.get("addr2"),
        ] if value
    )

    if action == "new_store":

        validate_new_candidate(conn, candidate)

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
            store["source_name"],
            address,
            latitude,
            longitude,
            extract_district(common["addr1"]),
            decision["category"],
        ))

        tea_house_id = cursor.lastrowid

    else:

        tea_house_id = decision["tea_house_id"]

        if get_existing(conn, tea_house_id) != store["existing"]:
            raise RuntimeError("Database changed after staging")

    existing = get_existing(conn, tea_house_id)

    first_collected = candidate["collected_at"]

    last_collected = max(
        detail["checked_at"]
        for detail in details.values()
    )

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
        store["source_name"],
        address,
        latitude,
        longitude,
        normalized["phone"],
        common.get("lclsSystm3"),
        SOURCE_URL,
        first_collected,
        last_collected,
    ))

    source_record_id = cursor.lastrowid

    add_collection_log(
        conn,
        source_record_id,
        f"contentTypeId={store['content_type_id']}",
        first_collected,
        "tourapi_extended_collection",
    )

    for endpoint, detail in details.items():

        add_collection_log(
            conn,
            source_record_id,
            endpoint,
            detail["checked_at"],
            "tourapi_extended_enrichment_batch_02",
        )

    if action != "evidence_only":

        opening_hours = merge_observations(
            existing["opening_hours"],
            normalized["opening_hours"]
        )

        closed_days = merge_observations(
            existing["closed_days"],
            normalized["closed_days"]
        )

        parking = merge_availability(
            existing["parking_available"],
            normalized["parking_available"]
        )

        conn.execute("""
            INSERT INTO tea_house_details (
                tea_house_id,
                opening_hours,
                closed_days,
                parking_available,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?)

            ON CONFLICT(tea_house_id) DO UPDATE SET
                opening_hours = excluded.opening_hours,
                closed_days = excluded.closed_days,
                parking_available = excluded.parking_available,
                updated_at = excluded.updated_at
        """, (
            tea_house_id,
            opening_hours,
            closed_days,
            parking,
            now(),
        ))

        if not existing["phone"] and normalized["phone"]:

            conn.execute("""
                UPDATE tea_houses
                SET phone = ?, updated_at = ?
                WHERE tea_house_id = ?
            """, (
                normalized["phone"],
                now(),
                tea_house_id,
            ))

    reference = (
        f"contentId={content_id}; "
        f"contentTypeId={store['content_type_id']}; "
        f"scope={scope}; "
        f"fusion_policy={action}; "
        f"source_modifiedtime={common.get('modifiedtime')}"
    )

    intro_checked = details["detailIntro2"]["checked_at"]

    for field in ["opening_hours", "closed_days"]:

        observation = normalized[field]

        if observation:

            add_evidence(
                conn,
                tea_house_id,
                source_record_id,
                field,
                observation["text"],
                intro_checked,
                reference,
            )

    if normalized["parking_available"] != "unknown":

        add_evidence(
            conn,
            tea_house_id,
            source_record_id,
            "parking_available",
            normalized["parking_available"],
            intro_checked,
            reference,
        )

    if normalized["phone"]:

        phone_conflict = bool(
            existing["phone"]
            and re.sub(r"\D", "", existing["phone"])
            != normalized["phone"]
        )

        add_evidence(
            conn,
            tea_house_id,
            source_record_id,
            "phone",
            normalized["phone"],
            intro_checked,
            (
                reference
                + f"; phone_conflict={phone_conflict}"
            ),
        )

    for evidence in store["special_evidence"]:

        endpoint = evidence["source_endpoint"]

        add_evidence(
            conn,
            tea_house_id,
            source_record_id,
            evidence["field"],
            evidence["value"],
            details[endpoint]["checked_at"],
            (
                f"contentId={content_id}; "
                f"scope={evidence['scope']}; "
                f"fusion_policy=evidence_only; "
                f"{evidence['note']}"
            ),
        )

    if action == "new_store":

        add_evidence(
            conn,
            tea_house_id,
            source_record_id,
            "category",
            decision["category"],
            details["detailCommon2"]["checked_at"],
            (
                f"{reference}; "
                f"Semantic review approved at {now()}"
            ),
        )

    if action == "evidence_only":

        if get_existing(conn, tea_house_id) != existing:
            raise RuntimeError(
                "Evidence-only record changed canonical fields"
            )

    print(
        f"{action.upper()}: "
        f"{tea_house_id} | {store['source_name']} | {scope}"
    )


def main():

    with STAGE_PATH.open("r", encoding="utf-8") as f:

        staging = json.load(f)
        stores = staging["prepared_stores"]

    if (
        len(stores) != 5
        or {s["source_place_id"] for s in stores} != EXPECTED_IDS
    ):

        raise RuntimeError("Unexpected staging records")

    with CANDIDATES_PATH.open(
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as f:

        candidates = {
            row["source_place_id"]: row
            for row in csv.DictReader(f)
        }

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

            expected_increases = {
                "tea_houses": 2,
                "place_sources": 5,
                "collection_logs": 20,
                "tea_house_details": 2,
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