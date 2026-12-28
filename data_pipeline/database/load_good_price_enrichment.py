import csv
import json
import re
import sqlite3
import unicodedata

from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]

CSV_PATH = (
    ROOT / "data_pipeline/data/raw/good_price_stores.csv"
)

SOURCE_DB = (
    ROOT / "data_pipeline/database/"
    "tea_express_all_candidates_enriched.db"
)

OUTPUT_DB = (
    ROOT / "data_pipeline/database/"
    "tea_express_price_enriched.db"
)

SOURCE_URL = "https://www.data.go.kr/data/3045247/fileData.do"

CHECKED_AT = datetime.now(timezone.utc).isoformat()


def normalize(value):
    value = unicodedata.normalize("NFKC", str(value or ""))
    return "".join(c for c in value.lower() if c.isalnum())


def address_key(address):
    match = re.search(
        r"([가-힣0-9·.]+(?:대로|로|길))\s*(\d+(?:-\d+)?)",
        address or "",
    )

    if not match:
        return None

    return normalize(match.group(1)), match.group(2)


def make_key(name, district, address):
    building = address_key(address)

    if not building or not name or not district:
        return None

    return normalize(name), normalize(district), building


def load_csv():
    for encoding in ("utf-8-sig", "cp949", "euc-kr"):
        try:
            with CSV_PATH.open(
                encoding=encoding, newline=""
            ) as file:
                reader = csv.DictReader(file)

                reader.fieldnames = [
                    column.strip()
                    for column in reader.fieldnames
                ]

                return list(reader)

        except UnicodeDecodeError:
            continue

    raise ValueError("CSV encoding could not be detected.")


def extract_menu(row):
    items = []

    for i in range(1, 5):
        name = (row.get(f"메뉴{i}") or "").strip()
        price = (row.get(f"가격{i}") or "").strip()

        if name in {"", "-", "없음"}:
            continue

        cleaned = price.replace(",", "").replace("원", "").strip()

        items.append({
            "name": name,
            "price": int(cleaned) if cleaned.isdigit() else None,
            "currency": "KRW",
        })

    return items


def main():
    if OUTPUT_DB.exists():
        raise FileExistsError(OUTPUT_DB)

    rows = load_csv()

    required = {"시도", "시군", "업소명", "주소"}

    if not rows or not required.issubset(rows[0]):
        raise ValueError("Unexpected CSV columns.")

    seoul_rows = [
        row for row in rows
        if row.get("시도", "").strip().startswith("서울")
    ]

    index = defaultdict(list)

    for row in seoul_rows:
        key = make_key(
            row["업소명"],
            row["시군"],
            row["주소"],
        )

        if key:
            index[key].append(row)

    source = sqlite3.connect(
        SOURCE_DB.resolve().as_uri() + "?mode=ro",
        uri=True,
    )

    source.row_factory = sqlite3.Row

    stores = source.execute(
        """
        SELECT tea_house_id, name_ko, district, road_address
        FROM tea_houses
        """
    ).fetchall()

    db_index = defaultdict(list)

    for store in stores:
        key = make_key(
            store["name_ko"],
            store["district"],
            store["road_address"],
        )

        if key:
            db_index[key].append(store)

    matches = []

    for key, candidates in db_index.items():
        public_rows = index.get(key, [])

        if len(candidates) == 1 and len(public_rows) == 1:
            items = extract_menu(public_rows[0])

            if items:
                matches.append((candidates[0], items))

    print("GOOD PRICE DATA ENRICHMENT")
    print("=" * 60)
    print(f"CSV records: {len(rows)}")
    print(f"Seoul records: {len(seoul_rows)}")
    print(f"Database stores: {len(stores)}")
    print(f"Unique matching candidates: {len(matches)}")

    if not matches:
        source.close()
        print("No matching records. Database unchanged.")
        return

    # 일치 후보 표시 후 사용자 확인
    for store, items in matches:
        print(
            store["tea_house_id"],
            store["name_ko"],
            store["road_address"],
        )
        print(json.dumps(items, ensure_ascii=False))

    if input("Approve these matches? [y/N]: ").lower() != "y":
        source.close()
        print("Cancelled. Database unchanged.")
        return

    destination = sqlite3.connect(OUTPUT_DB)

    added_menus = 0
    added_prices = 0

    try:
        source.backup(destination)
        destination.execute("PRAGMA foreign_keys = ON")

        with destination:
            for store, items in matches:
                store_id = store["tea_house_id"]

                destination.execute(
                    """
                    INSERT INTO tea_house_details (tea_house_id)
                    VALUES (?)
                    ON CONFLICT(tea_house_id) DO NOTHING
                    """,
                    (store_id,),
                )

                existing = destination.execute(
                    """
                    SELECT menu
                    FROM tea_house_details
                    WHERE tea_house_id = ?
                    """,
                    (store_id,),
                ).fetchone()[0]

                menu = json.loads(existing) if existing else []

                if not isinstance(menu, list):
                    raise ValueError("Unexpected existing menu format.")

                for item in items:
                    if item["name"] not in menu:
                        menu.append(item["name"])
                        added_menus += 1

                    # 개별 메뉴 가격 근거 보존
                    observed = json.dumps(item, ensure_ascii=False)

                    result = destination.execute(
                        """
                        INSERT INTO detail_evidence (
                            tea_house_id,
                            field_name,
                            observed_value,
                            source_type,
                            source_url,
                            reference_note,
                            checked_at
                        )
                        SELECT ?, 'menu', ?, 'official_website',
                               ?, ?, ?
                        WHERE NOT EXISTS (
                            SELECT 1
                            FROM detail_evidence
                            WHERE tea_house_id = ?
                              AND field_name = 'menu'
                              AND source_url = ?
                              AND observed_value = ?
                        )
                        """,
                        (
                            store_id,
                            observed,
                            SOURCE_URL,
                            "MOIS public CSV; snapshot 2026-09-30; "
                            "selected menu price, not full price range",
                            CHECKED_AT,
                            store_id,
                            SOURCE_URL,
                            observed,
                        ),
                    )

                    if result.rowcount and item["price"] is not None:
                        added_prices += 1

                destination.execute(
                    """
                    UPDATE tea_house_details
                    SET menu = ?, updated_at = ?
                    WHERE tea_house_id = ?
                    """,
                    (
                        json.dumps(menu, ensure_ascii=False),
                        CHECKED_AT,
                        store_id,
                    ),
                )

            integrity = destination.execute(
                "PRAGMA integrity_check"
            ).fetchone()[0]

            violations = destination.execute(
                "PRAGMA foreign_key_check"
            ).fetchall()

            if integrity != "ok" or violations:
                raise RuntimeError("Database validation failed.")

        print("\nTRANSACTION COMMITTED")
        print(f"Matched stores: {len(matches)}")
        print(f"New menu items: {added_menus}")
        print(f"New item price evidence: {added_prices}")
        print(f"Integrity check: {integrity}")
        print(f"Foreign key violations: {len(violations)}")
        print(f"New database: {OUTPUT_DB}")
        print("Original database modified: NO")
        print("API requests: 0")

    except Exception:
        destination.close()
        OUTPUT_DB.unlink(missing_ok=True)
        raise

    finally:
        destination.close()
        source.close()


if __name__ == "__main__":
    main()