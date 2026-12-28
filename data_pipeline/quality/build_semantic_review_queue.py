
"""Build a semantic review queue without modifying the database."""

import csv
import sqlite3

from collections import Counter, defaultdict
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[1]

DB_PATH = (
    BASE_DIR / "database"
    / "tea_express_visitseoul_completed.db"
)

PROCESSED_DIR = BASE_DIR / "data" / "processed"

OUTPUT_PATH = PROCESSED_DIR / "semantic_review_queue.csv"

TEA_KEYWORDS = (
    "찻집", "다원", "다실", "다방",
    "티하우스", "티룸", "티살롱",
    "전통차", "보이차", "쌍화",
    "차박물관", "차문화", "차마시는",
    "tea house", "teahouse",
    "tea room", "tearoom",
    "tea studio", "tea lounge",
)


def read_csv(path):
    if not path.is_file():
        raise FileNotFoundError(path)

    for encoding in ("utf-8-sig", "cp949"):
        try:
            with path.open(
                encoding=encoding,
                newline=""
            ) as file:
                return list(csv.DictReader(file))

        except UnicodeDecodeError:
            continue

    raise ValueError(f"Unsupported encoding: {path}")


def connect_read_only():
    connection = sqlite3.connect(
        DB_PATH.resolve().as_uri() + "?mode=ro",
        uri=True,
    )

    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA query_only = ON")

    return connection


def load_legacy_reviews():
    reviews = defaultdict(list)

    for row in read_csv(
        PROCESSED_DIR / "sbiz_tea_review.csv"
    ):
        status = row["review_status"].strip().lower()

        if status not in {"confirmed", "provisional"}:
            continue

        key = (
            "sbiz_public_data",
            row["source_place_id"].strip(),
        )

        reviews[key].append({
            "status": status,
            "category": row["category"],
            "evidence_url": row["evidence_url"],
            "reviewed_on": row["reviewed_on"],
            "note": row["review_note"],
        })

    return reviews


def load_exclusions():
    exclusions = defaultdict(list)

    for row in read_csv(
        PROCESSED_DIR / "sbiz_exclusions.csv"
    ):
        key = (
            "sbiz_public_data",
            row["source_place_id"].strip(),
        )

        exclusions[key].append(row)

    return exclusions


def assign_priority(
    name,
    source_categories,
    legacy_reviews,
    exclusion_records,
):
    if legacy_reviews or exclusion_records:
        return "P0", "Existing review or exclusion record"

    normalized_name = name.lower()

    name_match = any(
        keyword in normalized_name
        for keyword in TEA_KEYWORDS
    )

    category_match = "전통찻집" in source_categories

    if category_match and name_match:
        return "P1", "Tea-related name and source category"

    if category_match or name_match:
        return "P2", "Tea-related name or source category"

    return "P3", "No strong tea-related signal"


def main():
    if OUTPUT_PATH.exists():
        raise FileExistsError(
            f"Review queue already exists: {OUTPUT_PATH}"
        )

    reviews = load_legacy_reviews()
    exclusions = load_exclusions()

    connection = connect_read_only()

    try:
        connection.execute("BEGIN")

        stores = connection.execute(
            """
            SELECT *
            FROM tea_houses
            ORDER BY tea_house_id
            """
        ).fetchall()

        source_rows = connection.execute(
            """
            SELECT
                tea_house_id,
                provider,
                source_place_id,
                source_category
            FROM place_sources
            """
        ).fetchall()
    finally:
        connection.close()

    sources_by_store = defaultdict(list)
    stores_by_source_key = defaultdict(set)

    for source in source_rows:
        store_id = source["tea_house_id"]

        key = (
            source["provider"],
            source["source_place_id"],
        )

        sources_by_store[store_id].append(source)
        stores_by_source_key[key].add(store_id)

    ambiguous_keys = {
        key
        for key, store_ids in stores_by_source_key.items()
        if len(store_ids) > 1
    }

    if ambiguous_keys:
        raise ValueError(
            f"Ambiguous source keys: {len(ambiguous_keys)}"
        )

    queue = []
    review_matches = Counter()
    exclusion_matches = Counter()

    for store in stores:

        store_id = store["tea_house_id"]
        sources = sources_by_store[store_id]

        source_keys = [
            (source["provider"], source["source_place_id"])
            for source in sources
        ]

        source_categories = sorted({
            source["source_category"]
            for source in sources
            if source["source_category"]
        })

        matched_reviews = [
            review
            for key in source_keys
            for review in reviews.get(key, [])
        ]

        matched_exclusions = [
            exclusion
            for key in source_keys
            for exclusion in exclusions.get(key, [])
        ]

        is_unknown = (
            (store["category"] or "unknown").strip().lower()
            == "unknown"
        )

        bucket = (
            "unclassified" if is_unknown
            else "already_classified"
        )

        if matched_reviews:
            review_matches[bucket] += 1

        if matched_exclusions:
            exclusion_matches[bucket] += 1

        if not is_unknown:
            continue

        priority, reason = assign_priority(
            store["name_ko"] or "",
            source_categories,
            matched_reviews,
            matched_exclusions,
        )

        queue.append({
            "tea_house_id": store_id,
            "name_ko": store["name_ko"] or "",
            "district": store["district"] or "",
            "road_address": store["road_address"] or "",
            "source_keys": " | ".join(
                f"{provider}:{source_id}"
                for provider, source_id in source_keys
            ),
            "source_categories": " | ".join(
                source_categories
            ),
            "priority": priority,
            "priority_reason": reason,
            "legacy_review_status": " | ".join(
                item["status"]
                for item in matched_reviews
            ),
            "legacy_category": " | ".join(
                item["category"]
                for item in matched_reviews
            ),
            "legacy_evidence_url": " | ".join(
                item["evidence_url"]
                for item in matched_reviews
            ),
            "legacy_exclusion_status": " | ".join(
                item["review_status"]
                for item in matched_exclusions
            ),
            "legacy_exclusion_reason": " | ".join(
                item["reason"]
                for item in matched_exclusions
            ),
            "review_status": "pending",
            "category": "unknown",
            "evidence_url": "",
            "reviewed_on": "",
            "review_note": "",
        })

    queue.sort(
        key=lambda row: (
            row["priority"],
            row["district"] != "종로구",
            row["district"],
            row["tea_house_id"],
        )
    )

    if not queue:
        print("No unclassified candidates found.")
        return

    with OUTPUT_PATH.open(
        "x",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=list(queue[0].keys()),
        )

        writer.writeheader()
        writer.writerows(queue)

    print("\nSEMANTIC REVIEW QUEUE")
    print("=" * 60)

    print("Total stores:", len(stores))
    print("Unclassified candidates:", len(queue))

    print("\nLegacy review matches by store:")
    for key, count in review_matches.items():
        print(f"  {key}: {count}")

    print("\nLegacy exclusion matches by store:")
    for key, count in exclusion_matches.items():
        print(f"  {key}: {count}")

    unmatched_reviews = set(reviews) - set(stores_by_source_key)
    unmatched_exclusions = set(exclusions) - set(stores_by_source_key)

    print("\nUnmatched legacy review keys:", len(unmatched_reviews))
    print("Unmatched legacy exclusion keys:", len(unmatched_exclusions))

    print("\nPriority distribution:")

    counts = Counter(
        row["priority"] for row in queue
    )

    for priority in sorted(counts):
        print(f"  {priority}: {counts[priority]}")

    print("\nFirst 15 review candidates:")

    for row in queue[:15]:
        print(
            row["tea_house_id"],
            row["priority"],
            row["name_ko"],
            row["district"],
            row["source_categories"],
            sep=" | ",
        )

    print("\nOutput:", OUTPUT_PATH)
    print("Database modifications: None")
    print("External API calls: None")


if __name__ == "__main__":
    main()
