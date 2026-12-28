import json
import re
import sqlite3

from pathlib import Path
from contextlib import closing


ROOT = Path(__file__).resolve().parents[1]

BEFORE_DB = (
    ROOT / "database" / "tea_express_visitseoul_completed.db"
)

AFTER_DB = (
    ROOT / "database" / "tea_express_tourapi_enriched.db"
)

STAGE_PATH = (
    ROOT / "data" / "processed"
    / "tourapi_enrichment_stage_batch_01.json"
)

MATCHES = {
    "1063408": 83,
    "3446417": 90,
    "2718865": 241,
    "1945693": 74,
    "2782690": 115,
    "3567063": 240,
}

FIELDS = [
    "phone",
    "website_url",
    "category",
    "business_status",
    "opening_hours",
    "closed_days",
    "menu",
    "price_min",
    "price_max",
    "currency",
    "reservation_available",
    "parking_available",
    "english_menu",
    "english_speaking_staff",
    "english_tea_experience",
    "english_website",
]


def connect_readonly(path):

    uri = path.resolve(strict=True).as_uri() + "?mode=ro"

    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only = ON")

    return conn


def require(condition, message):

    if not condition:
        raise RuntimeError(message)


def is_known(field, value):

    if value is None:
        return False

    if isinstance(value, str):

        if value.strip().lower() in {
            "", "-", "unknown", "null", "none", "n/a"
        }:
            return False

    if field in {"opening_hours", "closed_days"}:

        parsed = json.loads(value)
        return bool(parsed.get("observations"))

    if field == "menu":
        return bool(json.loads(value))

    return True


def verify_preserved_records(before, after):

    tables = {
        "place_sources": "source_record_id",
        "collection_logs": "collection_id",
        "detail_evidence": "evidence_id",
    }

    for table, primary_key in tables.items():

        old_rows = before.execute(
            f"SELECT * FROM {table}"
        ).fetchall()

        new_rows = {
            row[primary_key]: dict(row)
            for row in after.execute(
                f"SELECT * FROM {table}"
            )
        }

        for row in old_rows:

            require(
                new_rows.get(row[primary_key]) == dict(row),
                f"Original record changed: {table}"
            )

        print(f"{table}: original records preserved")


def validate_loaded_data(conn, stores):

    print("\nPOST-LOAD VALIDATION")
    print("=" * 60)

    require(
        conn.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0] == "ok",
        "Integrity check failed"
    )

    require(
        not conn.execute(
            "PRAGMA foreign_key_check"
        ).fetchall(),
        "Foreign key violations detected"
    )

    actual_matches = {
        row["source_place_id"]: row["tea_house_id"]
        for row in conn.execute("""
            SELECT source_place_id, tea_house_id
            FROM place_sources
            WHERE provider = 'tourapi'
        """)
    }

    require(
        all(
            actual_matches.get(content_id) == tea_house_id
            for content_id, tea_house_id in MATCHES.items()
        ),
        "Unexpected TourAPI mappings"
    )
    
    for store in stores:

        tea_house_id = store["tea_house_id"]

        row = conn.execute("""
            SELECT
                t.phone,
                d.opening_hours,
                d.closed_days,
                d.menu
            FROM tea_houses AS t
            JOIN tea_house_details AS d
                ON t.tea_house_id = d.tea_house_id
            WHERE t.tea_house_id = ?
        """, (tea_house_id,)).fetchone()

        require(row is not None, "Missing detail record")

        for field in ["opening_hours", "closed_days"]:

            current = (
                json.loads(row[field])["observations"]
                if row[field] else []
            )

            old_value = store["existing"][field]

            if old_value:

                for observation in json.loads(
                    old_value
                )["observations"]:

                    require(
                        observation in current,
                        f"Old observation lost: {tea_house_id}"
                    )

            new_value = store["normalized"][field]

            if new_value:

                require(
                    new_value in current,
                    f"New observation missing: {tea_house_id}"
                )

        current_menu = json.loads(row["menu"] or "[]")

        old_menu = json.loads(
            store["existing"]["menu"] or "[]"
        )

        expected_menu = (
            old_menu + store["normalized"]["menu"]
        )

        require(
            all(item in current_menu for item in expected_menu),
            f"Menu information lost: {tea_house_id}"
        )

        common = store["source_details"][
            "detailCommon2"
        ]["items"][0]

        intro = store["source_details"][
            "detailIntro2"
        ]["items"][0]

        raw_phone = (
            common.get("tel")
            or intro.get("infocenterfood")
            or ""
        )

        digits = re.sub(r"\D", "", raw_phone)

        if len(digits) == 12 and digits.startswith("0507"):

            require(
                store["normalized"]["phone"] == digits,
                f"0507 normalization failed: {tea_house_id}"
            )

        old_phone = store["existing"]["phone"]

        require(
            row["phone"] == (
                old_phone or store["normalized"]["phone"]
            ),
            f"Unexpected phone value: {tea_house_id}"
        )

        print(f'{tea_house_id} | {store["source_name"]}: PASS')

    inconsistent_evidence = conn.execute("""
        SELECT COUNT(*)
        FROM detail_evidence AS e
        JOIN place_sources AS s
            ON e.source_record_id = s.source_record_id
        WHERE e.tea_house_id != s.tea_house_id
    """).fetchone()[0]

    require(
        inconsistent_evidence == 0,
        "Inconsistent evidence linkage"
    )

    print("Integrity check: ok")
    print("Foreign key violations: 0")
    print("Evidence linkage: PASS")

    print("\nRECORDED CONFLICTS")
    print("=" * 60)

    conflicts = conn.execute("""
        SELECT
            t.tea_house_id,
            t.name_ko,
            e.field_name,
            e.observed_value
        FROM detail_evidence AS e
        JOIN tea_houses AS t
            ON e.tea_house_id = t.tea_house_id
        WHERE e.source_type = 'tourapi'
          AND e.reference_note LIKE '%review_status=conflict%'
    """).fetchall()

    print("Recorded conflicts:", len(conflicts))

    for row in conflicts:
        print(dict(row))


def measure_quality(conn):

    rows = conn.execute("""
        SELECT
            t.phone,
            t.website_url,
            t.category,
            t.business_status,
            d.opening_hours,
            d.closed_days,
            d.menu,
            d.price_min,
            d.price_max,
            d.currency,
            d.reservation_available,
            d.parking_available,
            d.english_menu,
            d.english_speaking_staff,
            d.english_tea_experience,
            d.english_website

        FROM tea_houses AS t
        LEFT JOIN tea_house_details AS d
            ON t.tea_house_id = d.tea_house_id
    """).fetchall()

    total = len(rows)

    coverage = {
        field: sum(
            is_known(field, row[field])
            for row in rows
        )
        for field in FIELDS
    }

    details_count = conn.execute("""
        SELECT COUNT(*) FROM tea_house_details
    """).fetchone()[0]

    multi_source_count = conn.execute("""
        SELECT COUNT(*)
        FROM (
            SELECT tea_house_id
            FROM place_sources
            GROUP BY tea_house_id
            HAVING COUNT(DISTINCT provider) >= 2
        )
    """).fetchone()[0]

    return total, coverage, details_count, multi_source_count


def main():

    with STAGE_PATH.open("r", encoding="utf-8") as f:
        stores = json.load(f)

    with closing(connect_readonly(BEFORE_DB)) as before:

        with closing(connect_readonly(AFTER_DB)) as after:

            verify_preserved_records(before, after)

            validate_loaded_data(after, stores)

            old_total, old, old_details, old_multi = (
                measure_quality(before)
            )

            new_total, new, new_details, new_multi = (
                measure_quality(after)
            )

            require(
                old_total == new_total,
                "Store count changed unexpectedly"
            )

            print("\nDATA QUALITY COMPARISON")
            print("=" * 70)

            print(
                f'{"Field":25}'
                f'{"Before":>12}'
                f'{"After":>12}'
                f'{"Delta (pp)":>15}'
            )

            print("-" * 70)

            for field in FIELDS:

                old_pct = old[field] / old_total * 100
                new_pct = new[field] / new_total * 100

                print(
                    f"{field:25}"
                    f"{old_pct:11.2f}%"
                    f"{new_pct:11.2f}%"
                    f"{new_pct - old_pct:14.2f}"
                )

            print("\nTotal stores:", old_total, "->", new_total)

            print(
                "Stores with detail rows:",
                old_details, "->", new_details
            )

            print(
                "Multi-provider stores:",
                old_multi, "->", new_multi
            )

    print("\nAPI requests: 0")
    print("Database modifications: None")


if __name__ == "__main__":
    main()