import json

from pathlib import Path
from contextlib import closing

from data_pipeline.quality.evaluate_tourapi_enrichment import (
    connect_readonly,
    require,
    verify_preserved_records,
    validate_loaded_data,
    measure_quality,
)


ROOT = Path(__file__).resolve().parents[1]

BEFORE_DB = (
    ROOT / "database"
    / "tea_express_visitseoul_completed.db"
)

AFTER_DB = (
    ROOT / "database"
    / "tea_express_tourapi_enriched.db"
)

STAGE_PATH = (
    ROOT / "data" / "processed"
    / "tourapi_enrichment_stage_batch_01.json"
)

NEW_STORES = {
    "4135915": (242, "traditional_tea_house"),
    "4156031": (243, "traditional_tea_house"),
    "2941249": (244, "tea_house"),
    "4095956": (245, "tea_house"),
}

EXPECTED_MATCHES = {
    "1063408": 83,
    "3446417": 90,
    "2718865": 241,
    "1945693": 74,
    "2782690": 115,
    "3567063": 240,
    "4135915": 242,
    "4156031": 243,
    "2941249": 244,
    "4095956": 245,
}


def main():

    with STAGE_PATH.open("r", encoding="utf-8") as f:
        staged = json.load(f)

    with closing(connect_readonly(BEFORE_DB)) as before:

        with closing(connect_readonly(AFTER_DB)) as after:

            verify_preserved_records(before, after)
            validate_loaded_data(after, staged)

            actual_matches = {
                row["source_place_id"]: row["tea_house_id"]
                for row in after.execute("""
                    SELECT source_place_id, tea_house_id
                    FROM place_sources
                    WHERE provider = 'tourapi'
                """)
            }

            require(
                actual_matches == EXPECTED_MATCHES,
                "Unexpected TourAPI mappings"
            )

            print("\nNEW STORE VALIDATION")
            print("=" * 60)

            for content_id, expected in NEW_STORES.items():

                tea_house_id, category = expected

                row = after.execute("""
                    SELECT
                        t.name_ko,
                        t.category,
                        t.business_status,
                        s.source_record_id,
                        d.opening_hours,
                        d.menu
                    FROM tea_houses AS t
                    JOIN place_sources AS s
                        ON t.tea_house_id = s.tea_house_id
                    JOIN tea_house_details AS d
                        ON t.tea_house_id = d.tea_house_id
                    WHERE t.tea_house_id = ?
                      AND s.provider = 'tourapi'
                      AND s.source_place_id = ?
                """, (tea_house_id, content_id)).fetchone()

                require(row is not None, "Missing new store")

                require(
                    row["category"] == category,
                    "Invalid category"
                )

                require(
                    row["business_status"] == "unknown",
                    "Unexpected business status"
                )

                observations = json.loads(
                    row["opening_hours"]
                )["observations"]

                require(
                    any(
                        item.get("provider") == "tourapi"
                        and item.get("source_place_id") == content_id
                        for item in observations
                    ),
                    "Missing TourAPI observation"
                )

                require(
                    bool(json.loads(row["menu"])),
                    "Missing menu"
                )

                evidence = after.execute("""
                    SELECT COUNT(*)
                    FROM detail_evidence
                    WHERE tea_house_id = ?
                      AND source_record_id = ?
                      AND source_type = 'tourapi'
                      AND field_name = 'category'
                      AND observed_value = ?
                """, (
                    tea_house_id,
                    row["source_record_id"],
                    category,
                )).fetchone()[0]

                require(
                    evidence > 0,
                    "Missing category evidence"
                )

                print(
                    tea_house_id,
                    "|", row["name_ko"],
                    "| PASS"
                )

            tea_therapy = after.execute("""
                SELECT category
                FROM tea_houses
                WHERE tea_house_id = 115
            """).fetchone()

            require(
                tea_therapy["category"]
                == "tea_experience_venue",
                "Tea Therapy classification missing"
            )

            print("115 | Tea Therapy | PASS")

            old_total, old, old_details, old_multi = (
                measure_quality(before)
            )

            new_total, new, new_details, new_multi = (
                measure_quality(after)
            )

            print("\nEXTENDED QUALITY COMPARISON")
            print("=" * 70)

            print(
                f'{"Field":25}'
                f'{"Before":>12}'
                f'{"After":>12}'
                f'{"Delta(pp)":>12}'
            )

            for field in old:

                old_pct = old[field] / old_total * 100
                new_pct = new[field] / new_total * 100

                print(
                    f"{field:25}"
                    f"{old_pct:11.2f}%"
                    f"{new_pct:11.2f}%"
                    f"{new_pct - old_pct:12.2f}"
                )

            print("\nTotal stores:", old_total, "->", new_total)
            print("Detail rows:", old_details, "->", new_details)
            print("Multi-provider stores:", old_multi, "->", new_multi)

            require(
                new_total == old_total + 4,
                "Unexpected store count"
            )

    print("\nDatabase modifications: None")
    print("API requests: 0")


if __name__ == "__main__":
    main()