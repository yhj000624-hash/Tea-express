import csv
import re
import sqlite3

from pathlib import Path
from collections import defaultdict, Counter
from contextlib import closing

from data_pipeline.quality.build_tourapi_matching_review import (
    normalize_name,
    extract_district,
    building_key,
    compare,
)


ROOT = Path(__file__).resolve().parents[1]

DB_PATH = (
    ROOT / "database"
    / "tea_express_tourapi_enriched.db"
)

INPUT_PATH = (
    ROOT / "data" / "processed"
    / "tourapi_seoul_extended_candidates.csv"
)

MATCH_OUTPUT = (
    ROOT / "data" / "processed"
    / "tourapi_extended_matching_review.csv"
)

DISCOVERY_OUTPUT = (
    ROOT / "data" / "processed"
    / "tourapi_extended_discovery_queue.csv"
)

EXCLUDED_IDS = {
    "4156898",  # Palgakdang Cafe
}

STRONG_KEYWORDS = [
    "찻집",
    "티하우스",
    "티룸",
    "티카페",
    "전통차",
    "다원",
    "다실",
    "보이차",
    "쌍화",
    "말차",
    "밀크티",
    "버블티",
    "꽃차",
    "다도",
    "차문화",
    "차박물관",
    "차공방",
    "티샵",
    "티클래스",
    "티테라피",
    "오설록",
    "teahouse",
    "tearoom",
    "teashop",
    "teabar",
    "teastudio",
    "matcha",
    "bubbletea",
    "milktea",
]

BROAD_KEYWORDS = [
    "다방",
]


def load_inputs():

    uri = DB_PATH.resolve(strict=True).as_uri() + "?mode=ro"

    with closing(sqlite3.connect(uri, uri=True)) as conn:

        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only = ON")

        stores = [
            dict(row)
            for row in conn.execute("""
                SELECT
                    tea_house_id,
                    name_ko,
                    district,
                    road_address,
                    category
                FROM tea_houses
            """)
        ]

        linked_ids = {
            row[0]
            for row in conn.execute("""
                SELECT source_place_id
                FROM place_sources
                WHERE provider = 'tourapi'
            """)
        }

    with INPUT_PATH.open(
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as f:

        sources = list(csv.DictReader(f))

    return stores, linked_ids, sources


def create_indexes(stores):

    name_index = defaultdict(set)
    building_index = defaultdict(set)
    district_index = defaultdict(set)

    targets = {}

    for store in stores:

        store_id = store["tea_house_id"]

        store["district"] = (
            store["district"]
            or extract_district(store["road_address"])
        )

        targets[store_id] = store

        name = normalize_name(store["name_ko"])
        building = building_key(store["road_address"])
        district = store["district"]

        if name:
            name_index[name].add(store_id)

        if building:
            building_index[building].add(store_id)

        if district:
            district_index[district].add(store_id)

    return (
        targets,
        name_index,
        building_index,
        district_index,
    )


def discovery_priority(source):

    if source["category_code"] == "FD050200":
        return "P0", "tourapi_tea_house_category"

    name = normalize_name(source["name"])

    keywords = [
        keyword
        for keyword in STRONG_KEYWORDS
        if normalize_name(keyword) in name
    ]

    if keywords:
        return "P1", " | ".join(keywords)

    broad_hits = [
        keyword
        for keyword in BROAD_KEYWORDS
        if keyword in name
    ]

    if broad_hits:
        return "P2", " | ".join(broad_hits)

    if re.search(
        r"\btea\b",
        source["name"].casefold()
    ):

        return "P2", "English tea keyword"

    return None, None


def write_csv(path, records, fieldnames):

    with path.open(
        "x",
        encoding="utf-8-sig",
        newline=""
    ) as f:

        writer = csv.DictWriter(
            f,
            fieldnames=fieldnames
        )

        writer.writeheader()
        writer.writerows(records)


def main():

    if MATCH_OUTPUT.exists() or DISCOVERY_OUTPUT.exists():
        raise SystemExit("ERROR: Output file already exists")

    stores, linked_ids, sources = load_inputs()

    (
        targets,
        name_index,
        building_index,
        district_index,
    ) = create_indexes(stores)

    matches = []
    discoveries = []
    comparison_count = 0

    print("EXTENDED ENTITY RESOLUTION")
    print("=" * 60)
    print("Database stores:", len(stores))
    print("TourAPI records:", len(sources))
    print("Already linked:", len(linked_ids))
    print("Full comparison pairs:", len(stores) * len(sources))

    for source in sources:

        source_id = source["source_place_id"]

        if source_id in linked_ids or source_id in EXCLUDED_IDS:
            continue

        name = normalize_name(source["name"])
        building = building_key(source["road_address"])
        district = extract_district(source["road_address"])

        candidate_ids = (
            name_index.get(name, set())
            | building_index.get(building, set())
            | district_index.get(district, set())
        )

        source_matches = []

        for store_id in sorted(candidate_ids):

            target = targets[store_id]

            comparison_count += 1

            match_type, similarity = compare(
                source,
                target
            )

            if not match_type:
                continue

            if match_type == "exact_name_same_building":

                priority = (
                    "P0"
                    if target["category"] in {None, "", "unknown"}
                    else "P1"
                )

            else:

                priority = "P2"

            source_matches.append({
                "tourapi_id": source_id,
                "tourapi_name": source["name"],
                "tourapi_address": source["road_address"],
                "content_type_id": source["content_type_id"],
                "category_code": source["category_code"],
                "tea_house_id": store_id,
                "db_name": target["name_ko"],
                "db_address": target["road_address"],
                "db_category": target["category"],
                "match_type": match_type,
                "name_similarity": round(similarity, 4),
                "priority": priority,
                "review_status": "pending",
            })

        if source_matches:

            matches.extend(source_matches)

        else:

            priority, reason = discovery_priority(source)

            if priority:

                discoveries.append({
                    "tourapi_id": source_id,
                    "tourapi_name": source["name"],
                    "tourapi_address": source["road_address"],
                    "district": district,
                    "content_type_id": source["content_type_id"],
                    "category_code": source["category_code"],
                    "priority": priority,
                    "reason": reason,
                    "review_status": "pending",
                })

    matches.sort(
        key=lambda row: (
            row["priority"],
            row["tourapi_name"],
        )
    )

    discoveries.sort(
        key=lambda row: (
            row["priority"],
            row["tourapi_name"],
        )
    )

    match_fields = [
        "tourapi_id", "tourapi_name", "tourapi_address",
        "content_type_id", "category_code",
        "tea_house_id", "db_name", "db_address",
        "db_category", "match_type", "name_similarity",
        "priority", "review_status",
    ]

    discovery_fields = [
        "tourapi_id", "tourapi_name", "tourapi_address",
        "district", "content_type_id", "category_code",
        "priority", "reason", "review_status",
    ]

    write_csv(MATCH_OUTPUT, matches, match_fields)

    write_csv(
        DISCOVERY_OUTPUT,
        discoveries,
        discovery_fields
    )

    print("\nMATCHING SUMMARY")
    print("=" * 60)
    print("Actual comparison pairs:", comparison_count)
    print("Matching pairs:", len(matches))

    print(
        "Distinct TourAPI records matched:",
        len({row["tourapi_id"] for row in matches})
    )

    print(
        "Distinct DB stores matched:",
        len({row["tea_house_id"] for row in matches})
    )

    print("\nMatch distribution:")

    for name, count in Counter(
        row["match_type"] for row in matches
    ).most_common():

        print(f"  {name}: {count}")

    print("\nHIGH PRIORITY MATCHES")

    for row in matches:

        if row["priority"] in {"P0", "P1"}:

            print(
                row["priority"],
                "|", row["tourapi_name"],
                "|", row["tea_house_id"],
                "|", row["db_name"],
                "|", row["db_category"],
            )

    print("\nNEW DISCOVERY CANDIDATES")
    print("=" * 60)
    print("Candidates:", len(discoveries))

    for priority, count in Counter(
        row["priority"] for row in discoveries
    ).most_common():

        print(f"  {priority}: {count}")

    print("\nFirst 30 discovery candidates:")

    for row in discoveries[:30]:

        print(
            row["tourapi_id"],
            "|", row["priority"],
            "|", row["tourapi_name"],
            "|", row["district"],
            "|", row["reason"],
        )

    print("\nMatching output:", MATCH_OUTPUT)
    print("Discovery output:", DISCOVERY_OUTPUT)
    print("API requests: 0")
    print("Database modifications: None")


if __name__ == "__main__":
    main()