import json
import sqlite3

from pathlib import Path
from datetime import datetime, timezone


ROOT = Path(__file__).resolve().parents[2]

SOURCE_DB = (
    ROOT / "data_pipeline/database/tea_express_price_enriched.db"
)

OUTPUT_DB = (
    ROOT / "data_pipeline/database/tea_express_offline_enriched.db"
)

JSON_PATH = (
    ROOT / "data_pipeline/data/raw/osm_targeted_enrichment.json"
)

CHECKED_AT = datetime.now(timezone.utc).isoformat()


def missing(value):
    return value is None or value in ("", "unknown")


def normalize_phone(value):
    digits = "".join(c for c in value if c.isdigit())

    if digits.startswith("82"):
        digits = digits[2:]

        if not digits.startswith("0"):
            digits = "0" + digits

    return digits


def add_evidence(conn, store_id, field, value, url, note):

    conn.execute(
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
        VALUES (?, ?, ?, 'third_party_website', ?, ?, ?)
        """,
        (
            store_id,
            field,
            value,
            url,
            "OpenStreetMap contributors; ODbL 1.0; " + note,
            CHECKED_AT,
        ),
    )


def main():

    if OUTPUT_DB.exists():
        raise FileExistsError(OUTPUT_DB)

    data = json.loads(
        JSON_PATH.read_text(encoding="utf-8-sig")
    )

    if data["license"] != "ODbL 1.0":
        raise ValueError("Unexpected license.")

    matches = {
        row["tea_house_id"]: row
        for row in data["matches"]
    }

    if matches[61]["osm_id"] != 555212525:
        raise ValueError("Unexpected OSM ID for store 61.")

    if matches[50]["osm_id"] != 3456979496:
        raise ValueError("Unexpected OSM ID for store 50.")

    source = sqlite3.connect(
        SOURCE_DB.resolve().as_uri() + "?mode=ro",
        uri=True,
    )

    destination = sqlite3.connect(OUTPUT_DB)
    destination.row_factory = sqlite3.Row

    try:
        source.backup(destination)

        destination.execute("PRAGMA foreign_keys = ON")

        with destination:

            for store_id, expected_address in (
                (61, "인사동길 47-9"),
                (50, "선유로 314"),
            ):

                store = destination.execute(
                    """
                    SELECT *
                    FROM tea_houses
                    WHERE tea_house_id = ?
                    """,
                    (store_id,),
                ).fetchone()

                if not store or expected_address not in (
                    store["road_address"] or ""
                ):
                    raise ValueError(
                        f"Address mismatch: {store_id}"
                    )

                match = matches[store_id]
                fields = match["missing_field_candidates"]
                url = match["source_url"]

                print(
                    f"\nSTORE: {store_id} | {store['name_ko']}"
                )

                if store_id == 61:

                    destination.execute(
                        """
                        INSERT INTO tea_house_details (tea_house_id)
                        VALUES (?)
                        ON CONFLICT(tea_house_id) DO NOTHING
                        """,
                        (store_id,),
                    )

                    details = destination.execute(
                        """
                        SELECT opening_hours
                        FROM tea_house_details
                        WHERE tea_house_id = ?
                        """,
                        (store_id,),
                    ).fetchone()

                    hours = fields["opening_hours"]

                    if missing(details["opening_hours"]):

                        observations = {
                            "observations": [{
                                "provider": "openstreetmap",
                                "source_place_id": "way/555212525",
                                "text": hours,
                                "collected_at": data["collected_at"],
                            }]
                        }

                        destination.execute(
                            """
                            UPDATE tea_house_details
                            SET opening_hours = ?, updated_at = ?
                            WHERE tea_house_id = ?
                            """,
                            (
                                json.dumps(observations),
                                CHECKED_AT,
                                store_id,
                            ),
                        )

                        print(f"UPDATED: opening_hours | {hours}")

                    add_evidence(
                        destination, store_id,
                        "opening_hours", hours, url,
                        "OSM observation; current hours not guaranteed.",
                    )

                    phone = normalize_phone(fields["phone"])

                    if missing(store["phone"]):

                        destination.execute(
                            """
                            UPDATE tea_houses
                            SET phone = ?
                            WHERE tea_house_id = ?
                            """,
                            (phone, store_id),
                        )

                        print(f"UPDATED: phone | {phone}")

                    add_evidence(
                        destination, store_id,
                        "phone", fields["phone"], url,
                        "OSM phone tag.",
                    )

                else:
                    # 지점 공용 번호 가능성 때문에 대표값 변경 금지
                    add_evidence(
                        destination, store_id,
                        "phone", fields["phone"], url,
                        "Possible shared branch telephone.",
                    )

                    print("EVIDENCE ONLY: phone")

            integrity = destination.execute(
                "PRAGMA integrity_check"
            ).fetchone()[0]

            violations = destination.execute(
                "PRAGMA foreign_key_check"
            ).fetchall()

            if integrity != "ok" or violations:
                raise RuntimeError("Validation failed.")

        print("\nTRANSACTION COMMITTED")
        print(f"Integrity check: {integrity}")
        print(f"Foreign key violations: {len(violations)}")
        print("Original database modified: NO")
        print("API requests: 0")
        print(f"Output: {OUTPUT_DB}")

    except Exception:
        destination.close()
        OUTPUT_DB.unlink(missing_ok=True)
        raise

    finally:
        destination.close()
        source.close()


if __name__ == "__main__":
    main()