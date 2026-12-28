import json
import sqlite3

from pathlib import Path
from contextlib import closing
from datetime import datetime, timezone

from data_pipeline.quality.build_tourapi_enrichment_stage import (
    clean_text,
    normalize_phone,
    normalize_availability,
    make_observation,
    get_item,
)


ROOT = Path(__file__).resolve().parents[1]

DB_PATH = (
    ROOT / "database"
    / "tea_express_tourapi_enriched.db"
)

INPUT_PATH = (
    ROOT / "data" / "raw"
    / "tourapi_extended_enrichment_batch_02.json"
)

OUTPUT_PATH = (
    ROOT / "data" / "processed"
    / "tourapi_mixed_enrichment_stage_batch_02.json"
)


DECISIONS = {
    "130648": {
        "tea_house_id": 122,
        "category": "tea_experience_venue",
        "scope": "museum_venue",
        "action": "enrich_existing",
    },
    "4012699": {
        "tea_house_id": 90,
        "category": "tea_house",
        "scope": "retail",
        "action": "evidence_only",
    },
    "4027247": {
        "tea_house_id": 240,
        "category": "tea_experience_venue",
        "scope": "retail",
        "action": "evidence_only",
    },
    "2969267": {
        "tea_house_id": None,
        "category": "tea_experience_venue",
        "scope": "tea_experience",
        "action": "new_store",
    },
    "4011381": {
        "tea_house_id": None,
        "category": "specialty_tea_shop",
        "scope": "retail",
        "action": "new_store",
    },
}

EXCLUSIONS = {
    "4054297": "Health supplement shop",
    "2854456": "Dessert and coffee cafe",
    "1941669": "General cafe and live pub",
}

FIELD_MAP = {
    "12": {
        "opening_hours": "usetime",
        "closed_days": "restdate",
        "phone": "infocenter",
        "parking_available": "parking",
    },
    "14": {
        "opening_hours": "usetimeculture",
        "closed_days": "restdateculture",
        "phone": "infocenterculture",
        "parking_available": "parkingculture",
    },
    "38": {
        "opening_hours": "opentime",
        "closed_days": "restdateshopping",
        "phone": "infocentershopping",
        "parking_available": "parkingshopping",
    },
}


def scoped_observation(content_id, value, scope):

    observation = make_observation(
        content_id,
        value
    )

    if observation:
        observation["scope"] = scope

    return observation


def main():

    if OUTPUT_PATH.exists():
        raise SystemExit("ERROR: Output already exists")

    with INPUT_PATH.open("r", encoding="utf-8") as f:
        stores = json.load(f)

    prepared = []
    excluded = []

    uri = DB_PATH.resolve(strict=True).as_uri() + "?mode=ro"

    with closing(sqlite3.connect(uri, uri=True)) as conn:

        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only = ON")

        for store in stores:

            content_id = store["source_place_id"]

            if content_id in EXCLUSIONS:

                excluded.append({
                    "source_place_id": content_id,
                    "name": store["name"],
                    "decision": "excluded",
                    "reason": EXCLUSIONS[content_id],
                })

                print(
                    "EXCLUDED:",
                    store["name"],
                    "|", EXCLUSIONS[content_id]
                )

                continue

            if content_id not in DECISIONS:
                raise RuntimeError("Unexpected content ID")

            decision = DECISIONS[content_id]
            scope = decision["scope"]

            content_type = store["content_type_id"]
            mapping = FIELD_MAP[content_type]

            common = get_item(store, "detailCommon2")
            intro = get_item(store, "detailIntro2")

            normalized = {
                "opening_hours": scoped_observation(
                    content_id,
                    intro.get(mapping["opening_hours"]),
                    scope,
                ),
                "closed_days": scoped_observation(
                    content_id,
                    intro.get(mapping["closed_days"]),
                    scope,
                ),
                "phone": normalize_phone(
                    clean_text(common.get("tel"))
                    or intro.get(mapping["phone"])
                ),
                "parking_available": normalize_availability(
                    intro.get(mapping["parking_available"])
                ),
                "menu": [],
                "reservation_available": "unknown",
            }

            existing = None

            if decision["tea_house_id"] is not None:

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
                """, (decision["tea_house_id"],)).fetchone()

                if row is None:
                    raise RuntimeError("Target store missing")

                existing = dict(row)

            special_evidence = []

            if content_id == "2969267":

                special_evidence.append({
                    "field": "reservation_available",
                    "value": "yes",
                    "scope": "tea_tasting",
                    "source_endpoint": "detailCommon2",
                    "note": (
                        "Tea tasting reservation available. "
                        "General seating reservation not verified."
                    ),
                })

            extra_info = store["details"].get(
                "detailInfo2", {}
            ).get("items", [])

            prepared.append({
                "source_place_id": content_id,
                "source_name": store["name"],
                "source_address": store["road_address"],
                "content_type_id": content_type,
                "decision": decision,
                "existing": existing,
                "normalized": normalized,
                "special_evidence": special_evidence,
                "source_details": store["details"],
            })

            print("\n" + "=" * 60)
            print("Store:", store["name"])
            print("Action:", decision["action"])
            print("Scope:", scope)
            print("Category:", decision["category"])

            if existing:

                print(
                    "Existing hours:",
                    existing["opening_hours"]
                )

            print(
                "New hours:",
                normalized["opening_hours"]
            )

            print(
                "Closed days:",
                normalized["closed_days"]
            )

            print("Phone:", normalized["phone"])
            print("Parking:", normalized["parking_available"])

            if extra_info:

                print("Additional information:")

                for item in extra_info:

                    print("  Name:", item.get("infoname"))
                    print("  Value:", item.get("infotext"))

    if len(prepared) != 5 or len(excluded) != 3:
        raise RuntimeError("Unexpected review count")

    output = {
        "prepared_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "review_status": "proposed",
        "prepared_stores": prepared,
        "excluded_stores": excluded,
    }

    with OUTPUT_PATH.open("x", encoding="utf-8") as f:

        json.dump(
            output,
            f,
            ensure_ascii=False,
            indent=2
        )

    print("\n" + "=" * 60)
    print("MIXED STAGING SUMMARY")
    print("Prepared stores:", len(prepared))
    print("Excluded stores:", len(excluded))
    print("Output:", OUTPUT_PATH)
    print("Database modifications: None")
    print("API requests: 0")


if __name__ == "__main__":
    main()