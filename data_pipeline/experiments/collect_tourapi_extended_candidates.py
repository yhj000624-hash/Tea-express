import os
import csv
import requests

from pathlib import Path
from datetime import datetime, timezone
from collections import Counter
from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[1]

load_dotenv(ROOT.parent / ".env")

API_KEY = os.getenv("TOUR_API_KEY", "").strip()

URL = (
    "https://apis.data.go.kr/"
    "B551011/KorService2/areaBasedList2"
)

OUTPUT_PATH = (
    ROOT / "data" / "processed"
    / "tourapi_seoul_extended_candidates.csv"
)

CONTENT_TYPES = ["12", "14", "38", "39"]

PAGE_SIZE = 100
MAX_REQUESTS = 100


def main():

    if not API_KEY:
        raise SystemExit("ERROR: TOUR_API_KEY not found")

    if OUTPUT_PATH.exists():
        raise SystemExit("ERROR: Output already exists")

    records = []
    seen = set()
    request_count = 0

    print("TOUR API EXTENDED COLLECTION")
    print("=" * 60)

    for content_type in CONTENT_TYPES:

        page = 1
        collected = 0
        expected_total = None

        print("\nContent type:", content_type)

        while True:

            if request_count >= MAX_REQUESTS:
                raise RuntimeError("Request budget exceeded")

            params = {
                "serviceKey": API_KEY,
                "MobileOS": "ETC",
                "MobileApp": "TeaExpress",
                "_type": "json",
                "lDongRegnCd": "11",
                "contentTypeId": content_type,
                "numOfRows": PAGE_SIZE,
                "pageNo": page,
                "arrange": "A",
            }

            request_count += 1

            try:

                response = requests.get(
                    URL,
                    params=params,
                    timeout=20,
                    allow_redirects=False,
                )

                if response.status_code != 200:
                    raise RuntimeError(
                        f"HTTP status: {response.status_code}"
                    )

                data = response.json()

            except requests.RequestException as exc:

                raise RuntimeError(
                    type(exc).__name__
                ) from None

            except ValueError:

                raise RuntimeError("Invalid JSON") from None

            payload = data.get("response", {})
            header = payload.get("header", {})
            body = payload.get("body", {})

            if str(header.get("resultCode")) != "0000":
                raise RuntimeError("TourAPI request failed")

            total = int(body.get("totalCount", 0))

            if expected_total is None:
                expected_total = total

            elif total != expected_total:
                raise RuntimeError("Total count changed")

            items = body.get("items") or {}

            items = (
                items.get("item", [])
                if isinstance(items, dict)
                else []
            )

            if isinstance(items, dict):
                items = [items]

            for item in items:

                content_id = item.get("contentid")

                if not content_id or content_id in seen:
                    raise RuntimeError("Invalid or duplicate ID")

                if str(item.get("contenttypeid")) != content_type:
                    raise RuntimeError("Content type mismatch")

                seen.add(content_id)

                records.append({
                    "provider": "tourapi",
                    "source_place_id": content_id,
                    "name": item.get("title"),
                    "road_address": item.get("addr1"),
                    "address_detail": item.get("addr2"),
                    "latitude": item.get("mapy"),
                    "longitude": item.get("mapx"),
                    "phone": item.get("tel"),
                    "content_type_id": content_type,
                    "category_code": item.get("lclsSystm3"),
                    "source_category": item.get("lclsSystm3"),
                    "source_modified_at": item.get("modifiedtime"),
                    "collected_at": datetime.now(
                        timezone.utc
                    ).isoformat(),
                })

            collected += len(items)

            print(
                f"  Page {page}: "
                f"{collected}/{expected_total}"
            )

            if collected == expected_total:
                break

            if not items or collected > expected_total:
                raise RuntimeError("Pagination inconsistency")

            page += 1

    if not records:
        raise RuntimeError("No records collected")

    with OUTPUT_PATH.open(
        "x",
        encoding="utf-8-sig",
        newline=""
    ) as f:

        writer = csv.DictWriter(
            f,
            fieldnames=list(records[0].keys())
        )

        writer.writeheader()
        writer.writerows(records)

    print("\nCOLLECTION SUMMARY")
    print("=" * 60)

    for category, count in Counter(
        row["content_type_id"] for row in records
    ).items():

        print(category, ":", count)

    print("Total records:", len(records))
    print("API requests:", request_count)
    print("Output:", OUTPUT_PATH)
    print("Database modifications: None")


if __name__ == "__main__":
    main()