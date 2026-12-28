import os
import csv
import json
import requests

from pathlib import Path
from collections import Counter
from datetime import datetime, timezone
from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[1]

load_dotenv(ROOT.parent / ".env")

API_KEY = os.getenv("TOUR_API_KEY", "").strip()

BASE_URL = "https://apis.data.go.kr/B551011/KorService2"

CANDIDATES_PATH = (
    ROOT / "data" / "processed"
    / "tourapi_seoul_cafe_tea_candidates_clean.csv"
)

MATCHING_PATH = (
    ROOT / "data" / "processed"
    / "tourapi_matching_review.csv"
)

OUTPUT_PATH = (
    ROOT / "data" / "raw"
    / "tourapi_enrichment_batch_01.json"
)

ENDPOINTS = [
    "detailCommon2",
    "detailIntro2",
    "detailInfo2",
]

MAX_STORES = 20
MAX_REQUESTS = 60


def load_csv(path):

    with path.open(
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as f:

        return list(csv.DictReader(f))


def select_candidates():

    candidates = load_csv(CANDIDATES_PATH)
    matching = load_csv(MATCHING_PATH)

    matched_ids = {
        row["tourapi_id"]
        for row in matching
        if row["match_type"] != "unmatched"
    }

    return [
        row for row in candidates
        if (
            row["category_code"] == "FD050200"
            or row["source_place_id"] in matched_ids
        )
    ]


def collect_detail(endpoint, content_id, content_type_id):

    checked_at = datetime.now(timezone.utc).isoformat()

    params = {
        "serviceKey": API_KEY,
        "MobileOS": "ETC",
        "MobileApp": "TeaExpress",
        "_type": "json",
        "contentId": content_id,
        "numOfRows": 100,
        "pageNo": 1,
    }

    if endpoint != "detailCommon2":
        params["contentTypeId"] = content_type_id

    result = {
        "endpoint": endpoint,
        "checked_at": checked_at,
        "status": "failed",
        "items": [],
    }

    try:

        response = requests.get(
            f"{BASE_URL}/{endpoint}",
            params=params,
            timeout=20,
            allow_redirects=False,
        )

        result["http_status"] = response.status_code

        if response.status_code != 200:
            return result

        data = response.json()

    except requests.RequestException as exc:

        result["error"] = type(exc).__name__
        return result

    except ValueError:

        result["error"] = "invalid_json"
        return result

    payload = data.get("response", {})
    header = payload.get("header", {})
    body = payload.get("body", {})

    if str(header.get("resultCode")) != "0000":
        result["error"] = "api_error"
        return result

    items = body.get("items") or {}
    items = items.get("item", []) if isinstance(items, dict) else []

    if isinstance(items, dict):
        items = [items]

    for item in items:

        if str(item.get("contentid", content_id)) != str(content_id):
            result["error"] = "content_id_mismatch"
            return result

    result["items"] = [
        {
            key: value
            for key, value in item.items()
            if "image" not in key.lower()
            and "img" not in key.lower()
        }
        for item in items
    ]

    result["total_count"] = int(body.get("totalCount") or 0)

    if result["total_count"] != len(items):
        result["status"] = "incomplete"
    else:
        result["status"] = "success" if items else "empty"

    return result


def main():

    if not API_KEY:
        raise SystemExit("ERROR: TOUR_API_KEY not found")

    if OUTPUT_PATH.exists():
        raise SystemExit("ERROR: Output file already exists")

    candidates = select_candidates()

    if len(candidates) > MAX_STORES:
        raise SystemExit("Store budget exceeded")

    request_count = 0
    results = []
    statuses = Counter()

    print("TOUR API ENRICHMENT BATCH 01")
    print("=" * 60)
    print("Target stores:", len(candidates))

    for index, candidate in enumerate(candidates, 1):

        content_id = candidate["source_place_id"]

        print(
            f"\n[{index}/{len(candidates)}]",
            candidate["name"]
        )

        store_result = {
            "provider": "tourapi",
            "source_place_id": content_id,
            "name": candidate["name"],
            "road_address": candidate["road_address"],
            "source_category": candidate["source_category"],
            "source_modified_at": candidate["source_modified_at"],
            "details": {},
        }

        for endpoint in ENDPOINTS:

            if request_count >= MAX_REQUESTS:
                raise SystemExit("Request budget exceeded")

            request_count += 1

            result = collect_detail(
                endpoint,
                content_id,
                candidate["content_type_id"]
            )

            store_result["details"][endpoint] = result

            statuses[result["status"]] += 1

            print(
                f"  {endpoint}:",
                result["status"],
                "| records:",
                len(result["items"])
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