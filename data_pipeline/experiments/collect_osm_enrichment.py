import json
import math
import re
import sqlite3

from pathlib import Path
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
from urllib import response

import requests


ROOT = Path(__file__).resolve().parents[1]

DB = ROOT / "database/tea_express_all_candidates_enriched.db"

OUTPUT = ROOT / "data/raw/osm_targeted_enrichment.json"

OSM_URL = "https://overpass-api.de/api/interpreter"

QUERY = """
[out:json][timeout:50];
(
  nwr["amenity"~"^(cafe|restaurant|fast_food)$"]
    (37.41,126.73,37.72,127.20);

  nwr["shop"~"^(tea|coffee)$"]
    (37.41,126.73,37.72,127.20);

  nwr["cuisine"~"tea"]
    (37.41,126.73,37.72,127.20);
);
out center;
"""


def normalize(value):
    return re.sub(r"[\W_]+", "", value or "").casefold()


def distance_m(lat1, lon1, lat2, lon2):
    radius = 6371000

    p1, p2 = map(math.radians, [lat1, lat2])

    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(p1) * math.cos(p2)
        * math.sin(dlon / 2) ** 2
    )

    return 2 * radius * math.asin(min(1, math.sqrt(a)))


def missing(value):
    return value is None or str(value).strip().lower() in {
        "", "unknown", "null", "[]", "{}"
    }


def main():

    if OUTPUT.exists():
        raise FileExistsError(OUTPUT)

    print("OPENSTREETMAP ENRICHMENT")
    print("=" * 60)

    response = requests.post(
        OSM_URL,
        data={"data": QUERY},
        headers={
            "User-Agent": "Tea-Express/1.0 (Academic Research Project)",
            "Accept": "application/json",
        },
        timeout=75,
    )

    print("HTTP status:", response.status_code)

    if response.status_code in (406, 429, 504):
        print("Request rejected or server overloaded.")
        print("Collection stopped.")
        return

    response.raise_for_status()

    payload = response.json()

    if payload.get("remark"):
        raise RuntimeError("OSM response may be incomplete")

    osm_records = payload["elements"]

    print("OSM records retrieved:", len(osm_records))

    matches = []
    coverage = Counter()
    coordinate_missing = 0

    with closing(sqlite3.connect(
        DB.resolve().as_uri() + "?mode=ro", uri=True
    )) as conn:

        conn.row_factory = sqlite3.Row

        stores = conn.execute(
            """
            SELECT
                t.tea_house_id,
                t.name_ko,
                t.latitude,
                t.longitude,
                t.phone,
                t.website_url,
                d.opening_hours,
                d.reservation_available,
                d.parking_available
            FROM tea_houses t
            LEFT JOIN tea_house_details d
                ON t.tea_house_id = d.tea_house_id
            """
        ).fetchall()

        print("Database stores:", len(stores))

        for store in stores:

            if (
                store["latitude"] is None
                or store["longitude"] is None
            ):
                coordinate_missing += 1
                continue

            aliases = {
                normalize(store["name_ko"])
            }

            for row in conn.execute(
                """
                SELECT source_name
                FROM place_sources
                WHERE tea_house_id = ?
                """,
                (store["tea_house_id"],),
            ):
                aliases.add(normalize(row["source_name"]))

            aliases.discard("")

            candidates = []

            for item in osm_records:
                tags = item.get("tags", {})

                osm_names = {
                    normalize(tags.get("name")),
                    normalize(tags.get("name:ko")),
                    normalize(tags.get("official_name")),
                }

                osm_names.discard("")

                if not aliases & osm_names:
                    continue

                lat = item.get(
                    "lat", item.get("center", {}).get("lat")
                )

                lon = item.get(
                    "lon", item.get("center", {}).get("lon")
                )

                if lat is None or lon is None:
                    continue

                distance = distance_m(
                    store["latitude"],
                    store["longitude"],
                    lat,
                    lon,
                )

                # 매장 이름 일치 + 위치 80m 이내
                if distance <= 80:
                    candidates.append((item, distance))

            # 복수 매칭은 자동 선택하지 않음
            if len(candidates) != 1:
                continue

            item, distance = candidates[0]
            tags = item.get("tags", {})

            fields = {
                "opening_hours": tags.get("opening_hours"),
                "phone": (
                    tags.get("phone")
                    or tags.get("contact:phone")
                ),
                "website_url": (
                    tags.get("website")
                    or tags.get("contact:website")
                ),
                "reservation_available": tags.get("reservation"),
                "parking_available": tags.get("parking"),
            }

            available = {
                field: value
                for field, value in fields.items()
                if not missing(value)
                and missing(store[field])
            }

            print("\n" + "=" * 60)
            print(store["tea_house_id"], store["name_ko"])
            print("Distance:", round(distance, 1), "meters")

            for field, value in available.items():
                print(f"{field}: {value}")
                coverage[field] += 1

            matches.append({
                "tea_house_id": store["tea_house_id"],
                "name_ko": store["name_ko"],
                "distance_m": round(distance, 1),
                "osm_type": item["type"],
                "osm_id": item["id"],
                "source_url": (
                    f"https://www.openstreetmap.org/"
                    f"{item['type']}/{item['id']}"
                ),
                "missing_field_candidates": available,
            })

    with OUTPUT.open("x", encoding="utf-8") as file:
        json.dump(
            {
                "source": "OpenStreetMap contributors",
                "license": "ODbL 1.0",
                "license_url":
                    "https://www.openstreetmap.org/copyright",
                "collected_at":
                    datetime.now(timezone.utc).isoformat(),
                "matches": matches,
            },
            file,
            ensure_ascii=False,
            indent=2,
        )

    print("\nENRICHMENT SUMMARY")
    print("=" * 60)

    print("Matched stores:", len(matches))
    print("Stores without coordinates:", coordinate_missing)

    for field in (
        "opening_hours",
        "phone",
        "website_url",
        "reservation_available",
        "parking_available",
    ):
        print(f"{field:30}: {coverage[field]}")

    print("API requests: 1")
    print("Database modifications: None")
    print("Output:", OUTPUT)


if __name__ == "__main__":
    main()