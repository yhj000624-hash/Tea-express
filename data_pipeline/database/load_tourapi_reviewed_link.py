import json
import re
import sqlite3

from pathlib import Path
from datetime import datetime, timezone

from data_pipeline.database.enrich_existing_public_details import (
    walk_json,
    add_evidence,
    is_missing,
)


ROOT = Path(__file__).resolve().parents[1]

DB = ROOT / "database/tea_express_all_candidates_enriched.db"
RAW = ROOT / "data/raw/tourapi_enrichment_batch_01.json"

STORE_ID = 50
CONTENT_ID = "3458259"

SOURCE_URL = "https://www.data.go.kr/data/15101578/openapi.do"

NOW = datetime.now(timezone.utc).isoformat()


def main():

    with RAW.open(encoding="utf-8-sig") as file:
        data = json.load(file)

    records = [
        record for record in walk_json(data)
        if str(record.get("contentid")) == CONTENT_ID
    ]

    common = next(
        record for record in records
        if record.get("title") and record.get("addr1")
    )

    intro = next(
        record for record in records
        if record.get("opentimefood")
    )

    with sqlite3.connect(
        DB.resolve().as_uri() + "?mode=rw", uri=True
    ) as conn:

        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("BEGIN IMMEDIATE")

        store = conn.execute(
            """
            SELECT name_ko, road_address
            FROM tea_houses
            WHERE tea_house_id = ?
            """,
            (STORE_ID,),
        ).fetchone()

        if not store:
            raise ValueError("Database store not found")

        address_pattern = r"선유로\s*314(?![\d-])"

        for address in (store["road_address"], common["addr1"]):
            if not re.search(address_pattern, address or ""):
                raise ValueError("Address mismatch")

        if (
            "카페진정성" not in store["name_ko"].replace(" ", "")
            or "카페진정성" not in common["title"].replace(" ", "")
        ):
            raise ValueError("Name mismatch")

        # 기존 매장에 출처 연결
        conn.execute(
            """
            INSERT INTO place_sources (
                tea_house_id, provider, source_place_id,
                source_name, source_address, source_category,
                source_url, first_collected_at, last_collected_at
            )
            VALUES (?, 'tourapi', ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(provider, source_place_id) DO NOTHING
            """,
            (
                STORE_ID,
                CONTENT_ID,
                common["title"],
                common["addr1"],
                common.get("lclsSystm3"),
                SOURCE_URL,
                NOW,
                NOW,
            ),
        )

        source = conn.execute(
            """
            SELECT source_record_id, tea_house_id
            FROM place_sources
            WHERE provider = 'tourapi'
              AND source_place_id = ?
            """,
            (CONTENT_ID,),
        ).fetchone()

        if source["tea_house_id"] != STORE_ID:
            raise ValueError("Source already linked to another store")

        conn.execute(
            """
            INSERT INTO tea_house_details (tea_house_id)
            VALUES (?)
            ON CONFLICT(tea_house_id) DO NOTHING
            """,
            (STORE_ID,),
        )

        for field, raw_field in (
            ("opening_hours", "opentimefood"),
            ("closed_days", "restdatefood"),
            ("menu", "firstmenu"),
        ):
            raw_value = intro.get(raw_field)

            if is_missing(raw_value):
                continue

            if field == "menu":
                value = json.dumps(
                    [raw_value], ensure_ascii=False
                )
            else:
                value = json.dumps(
                    {
                        "observations": [{
                            "provider": "tourapi",
                            "source_place_id": CONTENT_ID,
                            "text": raw_value,
                        }]
                    },
                    ensure_ascii=False,
                )

            current = conn.execute(
                f"""
                SELECT {field}
                FROM tea_house_details
                WHERE tea_house_id = ?
                """,
                (STORE_ID,),
            ).fetchone()[0]

            if is_missing(current):
                conn.execute(
                    f"""
                    UPDATE tea_house_details
                    SET {field} = ?, updated_at = ?
                    WHERE tea_house_id = ?
                    """,
                    (value, NOW, STORE_ID),
                )

                print(f"UPDATED: {field} | {raw_value}")

            add_evidence(
                conn,
                STORE_ID,
                "tourapi",
                CONTENT_ID,
                field,
                raw_value,
                raw_value,
                "Previously collected TourAPI batch 01. "
                "Reviewed entity link: Tea House, Seonyu-ro 314. "
                "Timestamp represents local import/review.",
            )

        integrity = conn.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0]

        violations = conn.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()

        if integrity != "ok" or violations:
            raise RuntimeError("Validation failed")

        print("\nTRANSACTION COMMITTED")
        print("Integrity check:", integrity)
        print("Foreign key violations:", len(violations))
        print("API requests: 0")
        print("New stores: 0")


if __name__ == "__main__":
    main()