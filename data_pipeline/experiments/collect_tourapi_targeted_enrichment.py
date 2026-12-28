import os
import re
import json
import sqlite3

from pathlib import Path
from datetime import datetime, timezone
from contextlib import closing
from urllib.parse import unquote

import requests
from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[1]

load_dotenv(ROOT.parent / ".env")

API_KEY = os.getenv("TOUR_API_KEY")

BASE_URL = "https://apis.data.go.kr/B551011/KorService2"

DB = ROOT / "database/tea_express_all_candidates_enriched.db"

OUTPUT = ROOT / "data/raw/tourapi_targeted_enrichment_batch_01.json"

TARGETS = {
    91: "오설록",
    62: "월하보이",
    59: "도채비도반한찻집",
    61: "나무새찻집",
    76: "즐거운찻집",
    63: "명가원",
    6: "티하우스하다",
    222: "더 쌍화",
    30: "티하우스일지",
    45: "도담한방찻집",
}

API_REQUESTS = 0
MAX_REQUESTS = 30


def normalize_name(value):
    return re.sub(r"[\W_]+", "", value or "").casefold()


def building_key(address):
    match = re.search(
        r"([가-힣]+구)\s+"
        r"([가-힣0-9·.\-]+(?:로|길))\s+"
        r"(\d+(?:-\d+)?)",
        address or ""
    )

    return match.groups() if match else None


def request_api(endpoint, **params):
    global API_REQUESTS

    if API_REQUESTS >= MAX_REQUESTS:
        raise RuntimeError("Request budget exceeded")

    API_REQUESTS += 1

    query = {
        "serviceKey": unquote(API_KEY),
        "MobileOS": "ETC",
        "MobileApp": "TeaExpress",
        "_type": "json",
        **params,
    }

    try:
        response = requests.get(
            f"{BASE_URL}/{endpoint}",
            params=query,
            timeout=15,
        )

        if response.status_code != 200:
            raise RuntimeError(
                f"HTTP status: {response.status_code}"
            )

        result = response.json()["response"]

    except requests.RequestException as exc:
        # API Key가 포함된 요청 URL은 출력하지 않음
        raise RuntimeError(
            f"Request failed: {type(exc).__name__}"
        ) from None

    header = result["header"]

    if str(header["resultCode"]) != "0000":
        raise RuntimeError(
            f"TourAPI error: {header['resultCode']}"
        )

    body = result["body"]
    items = body.get("items") or {}

    if not isinstance(items, dict):
        items = {}

    records = items.get("item") or []

    if isinstance(records, dict):
        records = [records]

    return records, int(body.get("totalCount", len(records)))


def main():

    if not API_KEY:
        raise RuntimeError("TourAPI key not loaded")

    if OUTPUT.exists():
        raise FileExistsError(OUTPUT)

    results = []
    matched_count = 0
    completed_searches = 0

    print("TARGETED TOUR API ENRICHMENT")
    print("=" * 60)

    with closing(sqlite3.connect(
        DB.resolve().as_uri() + "?mode=ro", uri=True
    )) as conn:

        conn.row_factory = sqlite3.Row

        for store_id, keyword in TARGETS.items():

            store = conn.execute(
                """
                SELECT name_ko, road_address
                FROM tea_houses
                WHERE tea_house_id = ?
                """,
                (store_id,),
            ).fetchone()

            if not store:
                continue

            aliases = {
                normalize_name(store["name_ko"])
            }

            for row in conn.execute(
                """
                SELECT source_name
                FROM place_sources
                WHERE tea_house_id = ?
                """,
                (store_id,),
            ):
                aliases.add(normalize_name(row["source_name"]))

            if store_id == 91:
                aliases.add(
                    normalize_name("오설록 티하우스 MMCA")
                )

            print("\n" + "=" * 60)
            print(store_id, "|", store["name_ko"])

            try:
                records, total = request_api(
                    "searchKeyword2",
                    keyword=keyword,
                    lDongRegnCd=11,
                    numOfRows=100,
                    pageNo=1,
                )

                completed_searches += 1

                print("Search results:", total)

                # 검색 결과가 잘린 경우 자동 매칭하지 않음
                if total > len(records):
                    print("SKIPPED: incomplete search results")
                    continue

                target_building = building_key(
                    store["road_address"]
                )

                matches = [
                    item for item in records
                    if normalize_name(item.get("title")) in aliases
                    and target_building is not None
                    and building_key(item.get("addr1"))
                    == target_building
                ]

                if len(matches) != 1:
                    print("Unique confirmed match: NO")
                    continue

                item = matches[0]
                content_id = str(item["contentid"])
                content_type = str(item["contenttypeid"])

                linked = conn.execute(
                    """
                    SELECT tea_house_id
                    FROM place_sources
                    WHERE provider = 'tourapi'
                      AND source_place_id = ?
                    """,
                    (content_id,),
                ).fetchone()

                if linked:
                    print("SKIPPED: already linked")
                    continue

                print("MATCH:", item["title"])
                print("Content ID:", content_id)

                common, _ = request_api(
                    "detailCommon2",
                    contentId=content_id,
                )

                intro, _ = request_api(
                    "detailIntro2",
                    contentId=content_id,
                    contentTypeId=content_type,
                )

                results.append({
                    "tea_house_id": store_id,
                    "content_id": content_id,
                    "content_type_id": content_type,
                    "collected_at":
                        datetime.now(timezone.utc).isoformat(),
                    "search_record": item,
                    "detailCommon2": common,
                    "detailIntro2": intro,
                })

                matched_count += 1

                for record in intro:
                    for key in (
                        "opentimefood",
                        "restdatefood",
                        "firstmenu",
                        "treatmenu",
                        "parkingfood",
                        "reservationfood",
                        "usetimeculture",
                        "restdateculture",
                        "usetime",
                        "restdate",
                    ):
                        if record.get(key):
                            print(f"{key}: {record[key]}")

            except (RuntimeError, ValueError, KeyError) as exc:
                print("Collection stopped:", type(exc).__name__)
                break

    with OUTPUT.open("x", encoding="utf-8") as file:
        json.dump(results, file, ensure_ascii=False, indent=2)

    print("\nCOLLECTION SUMMARY")
    print("=" * 60)
    print("Target stores:", len(TARGETS))
    print("Completed searches:", completed_searches)
    print("Enrichment records collected:", matched_count)
    print("API requests:", API_REQUESTS)
    print("Database modifications: None")
    print("Output:", OUTPUT)


if __name__ == "__main__":
    main()