import os
import re
import sqlite3
from pathlib import Path

import requests
from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[2]

DB_PATH = (
    ROOT / "data_pipeline/database/"
    "tea_express_all_candidates_enriched.db"
)

load_dotenv(ROOT / ".env")

API_KEY = os.getenv("TAVILY_API_KEY")
API_URL = "https://api.tavily.com/search"

TARGET_IDS = [
    91, 62, 59, 61, 76,
    63, 6, 222, 30, 45,
]

FIELDS = {
    "opening_hours": "영업시간",
    "closed_days": "휴무일",
    "menu": "메뉴",
    "price_min": "가격",
    "price_max": "가격",
    "website_url": "공식 홈페이지",
    "phone": "전화번호",
}

PATTERNS = {
    "opening_hours": r"(?<!\d)(?:[01]?\d|2[0-4]):[0-5]\d",
    "closed_days": r"휴무|휴점|연중무휴|쉬는 날",
    "menu": r"메뉴|대표메뉴|전통차|홍차|녹차|보이차|다과",
    "price": r"\d[\d,]*\s*원",
    "phone": r"0\d{1,3}[- ]\d{3,4}[- ]\d{4}",
}


def is_missing(value):
    return value is None or str(value).strip().lower() in {
        "", "unknown", "null", "[]", "{}"
    }


def load_targets():
    with sqlite3.connect(
        DB_PATH.resolve().as_uri() + "?mode=ro",
        uri=True,
    ) as conn:

        conn.row_factory = sqlite3.Row

        placeholders = ",".join("?" for _ in TARGET_IDS)

        rows = conn.execute(
            f"""
            SELECT
                t.tea_house_id,
                t.name_ko,
                t.road_address,
                t.category,
                t.website_url,
                t.phone,
                d.opening_hours,
                d.closed_days,
                d.menu,
                d.price_min,
                d.price_max
            FROM tea_houses t
            LEFT JOIN tea_house_details d
                ON t.tea_house_id = d.tea_house_id
            WHERE t.tea_house_id IN ({placeholders})
            """,
            TARGET_IDS,
        ).fetchall()

        return sorted(
            rows,
            key=lambda row: TARGET_IDS.index(
                row["tea_house_id"]
            ),
        )


def search_store(session, store, missing_fields):
    keywords = " ".join(
        dict.fromkeys(FIELDS[field] for field in missing_fields)
    )

    query = (
        f'{store["name_ko"]} '
        f'{store["road_address"] or "서울"} '
        f'{keywords} 공식 인스타그램'
    )

    response = session.post(
        API_URL,
        json={
            "query": query,
            "search_depth": "basic",
            "max_results": 5,
            "include_answer": False,
            "include_raw_content": False,
            "exclude_domains": [
                "google.com",
                "maps.google.com",
                "map.kakao.com",
                "place.map.kakao.com",
            ],
        },
        timeout=20,
    )

    response.raise_for_status()

    return response.json().get("results", [])


def extract_candidates(content):
    candidates = {}

    for field, pattern in PATTERNS.items():
        matches = []

        for match in re.finditer(pattern, content):
            start = max(0, match.start() - 45)
            end = min(len(content), match.end() + 60)

            snippet = " ".join(content[start:end].split())

            if snippet not in matches:
                matches.append(snippet)

        if matches:
            candidates[field] = matches[:3]

    return candidates


def main():
    if not API_KEY:
        print("TAVILY_API_KEY not found.")
        return

    stores = load_targets()

    requests_count = 0
    stores_with_results = 0
    stores_with_candidates = 0

    print("TARGETED WEB ENRICHMENT")
    print("=" * 60)
    print(f"Target stores: {len(stores)}")

    with requests.Session() as session:

        session.headers.update({
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json",
        })

        for store in stores:

            missing = [
                field for field in FIELDS
                if is_missing(store[field])
            ]

            if not missing:
                continue

            print("\n" + "=" * 60)
            print(
                f'{store["tea_house_id"]} | '
                f'{store["name_ko"]}'
            )
            print(f'Address: {store["road_address"]}')
            print(f'Missing: {", ".join(missing)}')

            try:
                requests_count += 1
                results = search_store(session, store, missing)

            except requests.exceptions.HTTPError as error:
                status = error.response.status_code
                print(f"HTTP error: {status}")

                if status in {401, 403, 429, 432, 433}:
                    print("Authentication or usage limit: stopping.")
                    break

                continue

            except requests.exceptions.RequestException:
                print("Network request failed.")
                continue

            print(f"Search results: {len(results)}")

            if results:
                stores_with_results += 1

            found = False

            for result in results:

                print("\nTitle:", result.get("title"))
                print("URL:", result.get("url"))

                content = result.get("content") or ""
                candidates = extract_candidates(content)

                for field, snippets in candidates.items():
                    if field == "price":
                        if not {"price_min", "price_max"}.intersection(missing):
                            continue
                    elif field not in missing:
                        continue

                    found = True

                    for snippet in snippets:
                        print(f"  [{field}] {snippet}")

            if found:
                stores_with_candidates += 1

    print("\nENRICHMENT SUMMARY")
    print("=" * 60)
    print(f"Target stores: {len(stores)}")
    print(f"Stores with search results: {stores_with_results}")
    print(f"Stores with field candidates: {stores_with_candidates}")
    print(f"API requests: {requests_count}")
    print("Database modifications: None")
    print("Search content permanently saved: No")


if __name__ == "__main__":
    main()