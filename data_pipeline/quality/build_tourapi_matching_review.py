import csv
import re
import sqlite3
import unicodedata

from pathlib import Path
from collections import Counter
from contextlib import closing
from difflib import SequenceMatcher


ROOT = Path(__file__).resolve().parents[1]

DB_PATH = (
    ROOT / "database" / "tea_express_visitseoul_completed.db"
)

INPUT_PATH = (
    ROOT / "data" / "processed"
    / "tourapi_seoul_cafe_tea_candidates_clean.csv"
)

OUTPUT_PATH = (
    ROOT / "data" / "processed"
    / "tourapi_matching_review.csv"
)


def normalize_name(value):
    value = unicodedata.normalize("NFKC", value or "")
    return "".join(
        char for char in value.casefold()
        if char.isalnum()
    )


def extract_district(address):
    match = re.search(
        r"([가-힣]+구)\s",
        address or ""
    )
    return match.group(1) if match else ""


def building_key(address):
    address = unicodedata.normalize("NFKC", address or "")

    district = extract_district(address)

    match = re.search(
        r"([가-힣0-9·.]+(?:대로|로|길))\s+(\d+(?:-\d+)?)",
        address
    )

    if not match or not district:
        return None

    return (
        district,
        match.group(1),
        match.group(2)
    )


def load_database():

    uri = DB_PATH.resolve(strict=True).as_uri() + "?mode=ro"

    with closing(sqlite3.connect(uri, uri=True)) as conn:

        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only = ON")

        rows = conn.execute("""
            SELECT
                tea_house_id,
                name_ko,
                district,
                road_address,
                category
            FROM tea_houses
        """).fetchall()

    return [dict(row) for row in rows]


def compare(source, target):

    source_name = normalize_name(source["name"])
    target_name = normalize_name(target["name_ko"])

    source_address = building_key(source["road_address"])
    target_address = building_key(target["road_address"])

    source_district = extract_district(source["road_address"])
    target_district = target["district"] or ""

    if not source_name or not target_name:
        return None, 0.0

    similarity = SequenceMatcher(
        None,
        source_name,
        target_name
    ).ratio()

    same_name = source_name == target_name

    same_building = (
        source_address is not None
        and target_address is not None
        and source_address == target_address
    )

    if same_name and same_building:
        return "exact_name_same_building", similarity

    if same_name:

        if source_address and target_address:
            return "exact_name_address_conflict", similarity

        return "exact_name_address_unknown", similarity

    if same_building:
        return "same_building_review", similarity

    if (
        source_district
        and source_district == target_district
        and min(len(source_name), len(target_name)) >= 4
        and similarity >= 0.85
    ):
        return "similar_name_review", similarity

    return None, similarity


def main():

    if OUTPUT_PATH.exists():
        raise SystemExit("ERROR: Output file already exists")

    stores = load_database()

    with INPUT_PATH.open(
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as f:

        sources = list(csv.DictReader(f))

    results = []
    matched_ids = set()

    for source in sources:

        matches = []

        for target in stores:

            match_type, similarity = compare(source, target)

            if match_type:

                matches.append({
                    "tourapi_id": source["source_place_id"],
                    "tourapi_name": source["name"],
                    "tourapi_address": source["road_address"],
                    "tourapi_category": source["source_category"],
                    "tea_house_id": target["tea_house_id"],
                    "db_name": target["name_ko"],
                    "db_address": target["road_address"],
                    "db_category": target["category"],
                    "match_type": match_type,
                    "name_similarity": round(similarity, 4),
                    "review_status": "pending",
                })

        if matches:

            matched_ids.add(source["source_place_id"])
            results.extend(matches)

        else:

            results.append({
                "tourapi_id": source["source_place_id"],
                "tourapi_name": source["name"],
                "tourapi_address": source["road_address"],
                "tourapi_category": source["source_category"],
                "tea_house_id": "",
                "db_name": "",
                "db_address": "",
                "db_category": "",
                "match_type": "unmatched",
                "name_similarity": "",
                "review_status": "pending",
            })

    if not results:
        raise SystemExit("No review records generated")

    with OUTPUT_PATH.open(
        "x",
        encoding="utf-8-sig",
        newline=""
    ) as f:

        writer = csv.DictWriter(
            f,
            fieldnames=list(results[0].keys())
        )

        writer.writeheader()
        writer.writerows(results)

    print("TOUR API ENTITY RESOLUTION REVIEW")
    print("=" * 60)

    print("Database stores:", len(stores))
    print("TourAPI records:", len(sources))
    print("Comparison pairs:", len(stores) * len(sources))

    print("\nRecords with matching candidates:", len(matched_ids))
    print("Unmatched records:", len(sources) - len(matched_ids))

    print("\nMatch type distribution:")

    for match_type, count in Counter(
        row["match_type"] for row in results
    ).most_common():
        print(f"  {match_type}: {count}")

    print("\nTea house matching results:")

    for row in results:

        if row["tourapi_category"] == "찻집":

            print(
                row["tourapi_name"],
                "|", row["db_name"] or "NO MATCH",
                "|", row["match_type"],
                "|", row["name_similarity"]
            )

    print("\nOutput:", OUTPUT_PATH)
    print("API requests: 0")
    print("Database modifications: None")


if __name__ == "__main__":
    main()