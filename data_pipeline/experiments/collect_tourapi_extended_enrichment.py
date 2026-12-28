import csv
import json

from pathlib import Path
from collections import Counter

from data_pipeline.experiments.collect_tourapi_enrichment import (
    collect_detail,
    API_KEY,
)


ROOT = Path(__file__).resolve().parents[1]

SOURCE_PATH = (
    ROOT / "data" / "processed"
    / "tourapi_seoul_extended_candidates.csv"
)

MATCH_PATH = (
    ROOT / "data" / "processed"
    / "tourapi_extended_matching_review.csv"
)

DISCOVERY_PATH = (
    ROOT / "data" / "processed"
    / "tourapi_extended_discovery_queue.csv"
)

OUTPUT_PATH = (
    ROOT / "data" / "raw"
    / "tourapi_extended_enrichment_batch_02.json"
)

MAX_STORES = 12
MAX_REQUESTS = 36


def read_csv(path):

    with path.open(
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as f:

        return list(csv.DictReader(f))


def select_candidates():

    sources = {
        row["source_place_id"]: row
        for row in read_csv(SOURCE_PATH)
    }

    matches = read_csv(MATCH_PATH)
    discoveries = read_csv(DISCOVERY_PATH)

    selected = {}

    for row in matches:

        if row["match_type"] == "exact_name_same_building":

            content_id = row["tourapi_id"]

            selected.setdefault(content_id, [])

            selected[content_id].append({
                "reason": "exact_name_same_building",
                "tea_house_id": row["tea_house_id"],
                "db_name": row["db_name"],
            })

    for row in discoveries:

        content_id = row["tourapi_id"]

        selected.setdefault(content_id, [])

        selected[content_id].append({
            "reason": "new_candidate",
            "priority": row["priority"],
        })

    return [
        (sources[content_id], reasons)
        for content_id, reasons in selected.items()
    ]


def main():

    if not API_KEY:
        raise SystemExit("ERROR: TOUR_API_KEY not found")

    if OUTPUT_PATH.exists():
        raise SystemExit("ERROR: Output already exists")

    candidates = select_candidates()

    if len(candidates) > MAX_STORES:
        raise SystemExit("Target store budget exceeded")

    print("EXTENDED ENRICHMENT BATCH 02")
    print("=" * 60)
    print("Target stores:", len(candidates))

    results = []
    statuses = Counter()
    request_count = 0

    for index, (candidate, reasons) in enumerate(
        candidates, 1
    ):

        content_id = candidate["source_place_id"]
        content_type = candidate["content_type_id"]

        print("\n" + "=" * 60)

        print(
            f"[{index}/{len(candidates)}]",
            candidate["name"]
        )

        print("Content ID:", content_id)
        print("Content type:", content_type)

        endpoints = [
            "detailCommon2",
            "detailIntro2",
        ]

        if content_type != "39":
            endpoints.append("detailInfo2")

        store_result = {
            "provider": "tourapi",
            "source_place_id": content_id,
            "name": candidate["name"],
            "road_address": candidate["road_address"],
            "content_type_id": content_type,
            "category_code": candidate["category_code"],
            "review_reasons": reasons,
            "details": {},
        }

        for endpoint in endpoints:

            if request_count >= MAX_REQUESTS:
                raise RuntimeError("Request budget exceeded")

            request_count += 1

            result = collect_detail(
                endpoint,
                content_id,
                content_type
            )

            store_result["details"][endpoint] = result

            statuses[result["status"]] += 1

            print(
                endpoint,
                "|", result["status"],
                "| records:", len(result["items"])
            )

            if result["status"] != "success":
                continue

            if endpoint == "detailCommon2":

                first = result["items"][0]

                print(
                    "Modified:",
                    first.get("modifiedtime")
                )

                print(
                    "Overview:",
                    first.get("overview", "")[:400]
                )

            elif endpoint == "detailIntro2":

                for item in result["items"]:

                    for key, value in item.items():

                        if key in {
                            "contentid",
                            "contenttypeid",
                        }:
                            continue

                        if value is not None and str(value).strip():

                            print(f"  {key}: {value}")

            elif endpoint == "detailInfo2":

                print(
                    "Additional fields:",
                    list(result["items"][0].keys())
                )

        results.append(store_result)

    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with OUTPUT_PATH.open("x", encoding="utf-8") as f:

        json.dump(
            results,
            f,
            ensure_ascii=False,
            indent=2
        )

    print("\n" + "=" * 60)
    print("ENRICHMENT SUMMARY")
    print("Collected stores:", len(results))
    print("API requests:", request_count)

    for status, count in statuses.items():
        print(f"  {status}: {count}")

    print("Output:", OUTPUT_PATH)
    print("Database modifications: None")


if __name__ == "__main__":
    main()