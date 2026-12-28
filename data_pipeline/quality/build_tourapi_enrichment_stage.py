import csv
import json
import re
import sqlite3

from pathlib import Path
from contextlib import closing
from datetime import datetime, timezone
from string import digits


ROOT = Path(__file__).resolve().parents[1]

DB_PATH = (
    ROOT / "database" / "tea_express_tourapi_enriched.db"
)

INPUT_PATH = (
    ROOT / "data" / "raw"
    / "tourapi_enrichment_batch_01.json"
)

MATCHING_PATH = (
    ROOT / "data" / "processed"
    / "tourapi_matching_review.csv"
)

OUTPUT_PATH = (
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


def clean_text(value):

    if value is None:
        return None

    value = str(value).strip()

    if value.lower() in {
        "", "-", "unknown", "null", "none", "n/a"
    }:
        return None

    return value


def normalize_phone(value):

    value = clean_text(value)

    if not value:
        return None

    digits = re.sub(r"\D", "", value)

    if 9 <= len(digits) <= 11:
        return digits

    if len(digits) == 12 and digits.startswith("0507"):
        return digits

    return None


def normalize_availability(value):

    value = clean_text(value)

    if value == "가능":
        return "yes"

    if value in {"불가", "불가능"}:
        return "no"

    return "unknown"


def normalize_menu(*values):

    result = []

    for value in values:

        value = clean_text(value)

        if not value:
            continue

        for item in re.split(r"[/,]", value):

            item = re.sub(r"\s+등$", "", item).strip()

            if item and item not in result:
                result.append(item)

    return result


def make_observation(content_id, text):

    text = clean_text(text)

    if not text:
        return None

    return {
        "provider": "tourapi",
        "source_place_id": content_id,
        "text": text,
    }


def get_item(store, endpoint):

    detail = store["details"][endpoint]

    if detail["status"] != "success":
        raise RuntimeError(f"Missing data: {endpoint}")

    if len(detail["items"]) != 1:
        raise RuntimeError("Unexpected record count")

    return detail["items"][0]


def validate_matches():

    with MATCHING_PATH.open(
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as f:

        candidates = set()

        for row in csv.DictReader(f):

            if row["match_type"] == "exact_name_same_building":

                candidates.add((
                    row["tourapi_id"],
                    int(row["tea_house_id"])
                ))

    for content_id, tea_house_id in MATCHES.items():

        if (content_id, tea_house_id) not in candidates:
            raise RuntimeError("Invalid matching pair")


def main():

    if OUTPUT_PATH.exists():
        raise SystemExit("ERROR: Output already exists")

    validate_matches()

    with INPUT_PATH.open("r", encoding="utf-8") as f:
        stores = json.load(f)

    uri = DB_PATH.resolve(strict=True).as_uri() + "?mode=ro"

    results = []

    with closing(sqlite3.connect(uri, uri=True)) as conn:

        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only = ON")

        for store in stores:

            content_id = store["source_place_id"]

            if content_id not in MATCHES:
                continue

            tea_house_id = MATCHES[content_id]

            common = get_item(store, "detailCommon2")
            intro = get_item(store, "detailIntro2")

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

            if existing is None:
                raise RuntimeError("Target store not found")

            raw_phone = (
                clean_text(common.get("tel"))
                or clean_text(intro.get("infocenterfood"))
            )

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
                "phone": normalize_phone(raw_phone),
            }

            result = {
                "tea_house_id": tea_house_id,
                "provider": "tourapi",
                "source_place_id": content_id,
                "source_name": store["name"],
                "source_address": store["road_address"],
                "match_type": "exact_name_same_building",
                "existing": dict(existing),
                "normalized": normalized,
                "source_details": store["details"],
                "prepared_at": datetime.now(
                    timezone.utc
                ).isoformat(),
            }

            results.append(result)

            print("\n" + "=" * 60)
            print("Store:", existing["name_ko"])
            print("Database ID:", tea_house_id)

            print("\nEXISTING OPENING HOURS:")
            print(existing["opening_hours"])

            print("\nTOUR API OPENING HOURS:")
            print(normalized["opening_hours"])

            print("\nNORMALIZED MENU:")
            print(normalized["menu"])

            print("\nPARKING:")
            print(
                existing["parking_available"],
                "->",
                normalized["parking_available"]
            )

            print("\nRESERVATION:")
            print(
                existing["reservation_available"],
                "->",
                normalized["reservation_available"]
            )

    if len(results) != len(MATCHES):
        raise RuntimeError("Incomplete staging batch")

    if len({r["tea_house_id"] for r in results}) != len(MATCHES):
        raise RuntimeError("Duplicate target store detected")

    with OUTPUT_PATH.open("x", encoding="utf-8") as f:

        json.dump(
            results,
            f,
            ensure_ascii=False,
            indent=2
        )

    print("\n" + "=" * 60)
    print("STAGING SUMMARY")
    print("Prepared stores:", len(results))
    print("Output:", OUTPUT_PATH)
    print("API requests: 0")
    print("Database modifications: None")


if __name__ == "__main__":
    main()