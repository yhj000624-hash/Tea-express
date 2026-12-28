import json

from pathlib import Path
from collections import Counter


ROOT = Path(__file__).resolve().parents[1]

INPUT_PATH = (
    ROOT / "data" / "raw"
    / "tourapi_enrichment_batch_01.json"
)

MISSING_VALUES = {
    "",
    "-",
    "null",
    "none",
    "unknown",
    "n/a",
    "미정",
    "미제공",
    "정보 없음",
    "정보없음",
}


def is_present(value):

    if value is None:
        return False

    return str(value).strip().lower() not in MISSING_VALUES


def get_first_item(store, endpoint):

    items = store.get(
        "details", {}
    ).get(endpoint, {}).get("items", [])

    return items[0] if items else {}


def first_present(*values):

    for value in values:
        if is_present(value):
            return value

    return None


def extract_fields(store):

    common = get_first_item(store, "detailCommon2")
    intro = get_first_item(store, "detailIntro2")

    return {
        "opening_hours": intro.get("opentimefood"),
        "closed_days": intro.get("restdatefood"),
        "menu": first_present(
            intro.get("firstmenu"),
            intro.get("treatmenu")
        ),
        "website_url": common.get("homepage"),
        "phone": first_present(
            common.get("tel"),
            intro.get("infocenterfood")
        ),
        "reservation_available": intro.get("reservationfood"),
        "parking_available": intro.get("parkingfood"),
        "description": common.get("overview"),
    }


def main():

    with INPUT_PATH.open("r", encoding="utf-8") as f:
        stores = json.load(f)

    total = len(stores)

    if not total:
        raise SystemExit("ERROR: No stores found")

    coverage = Counter()
    profiling_rows = []

    for store in stores:

        fields = extract_fields(store)

        for field, value in fields.items():

            if is_present(value):
                coverage[field] += 1

        profiling_rows.append((store, fields))

    print("TOUR API ENRICHMENT PROFILING")
    print("=" * 60)
    print("Total stores:", total)

    print("\nFIELD COVERAGE")
    print("-" * 60)

    for field in profiling_rows[0][1]:

        available = coverage[field]
        missing = total - available
        percentage = available / total * 100

        print(
            f"{field:25s} "
            f"{available:2d}/{total} "
            f"({percentage:6.2f}%) "
            f"| missing: {missing}"
        )

    print("\nSTORE LEVEL DETAILS")

    for store, fields in profiling_rows:

        common = get_first_item(store, "detailCommon2")
        intro = get_first_item(store, "detailIntro2")

        print("\n" + "=" * 60)
        print("Name:", store["name"])
        print("Content ID:", store["source_place_id"])
        print("Category:", store["source_category"])
        print("Modified:", common.get("modifiedtime"))

        available_fields = sum(
            is_present(value)
            for value in fields.values()
        )

        print(
            "Available fields:",
            f"{available_fields}/{len(fields)}"
        )

        for field, value in fields.items():

            if field == "description":
                continue

            print(
                f"  {field}:",
                value if is_present(value) else "MISSING"
            )

        print("  firstmenu:", intro.get("firstmenu"))
        print("  treatmenu:", intro.get("treatmenu"))

    print("\nSOURCE FIELD INVENTORY")
    print("-" * 60)

    for endpoint in ["detailCommon2", "detailIntro2", "detailInfo2"]:

        populated_fields = Counter()

        for store in stores:

            items = store.get(
                "details", {}
            ).get(endpoint, {}).get("items", [])

            fields_found = set()

            for item in items:

                fields_found.update(
                    key
                    for key, value in item.items()
                    if is_present(value)
                )

            populated_fields.update(fields_found)

        print(f"\n{endpoint}:")

        for field, count in populated_fields.most_common():
            print(f"  {field}: {count}/{total}")

    print("\nAPI requests: 0")
    print("Database modifications: None")


if __name__ == "__main__":
    main()