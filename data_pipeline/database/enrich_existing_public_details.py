import json
import re
import sqlite3

from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

SOURCE_DB = ROOT / "database/tea_express_tourapi_enriched.db"
TARGET_DB = ROOT / "database/tea_express_tourapi_enriched_v2.db"

RAW_FILES = [
    ROOT / "data/raw/tourapi_enrichment_batch_01.json",
    ROOT / "data/raw/tourapi_extended_enrichment_batch_02.json",
]

CHECKED_AT = datetime.now(timezone.utc).isoformat()


def walk_json(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from walk_json(child)

    elif isinstance(value, list):
        for child in value:
            yield from walk_json(child)


def find_overview(content_id):
    for path in RAW_FILES:
        with path.open(encoding="utf-8-sig") as file:
            data = json.load(file)

        for record in walk_json(data):
            if (
                str(record.get("contentid")) == content_id
                and record.get("overview")
            ):
                return record["overview"]

    raise ValueError(f"Overview not found: {content_id}")


def is_missing(value):
    if value is None:
        return True

    if isinstance(value, str):
        return value.strip().lower() in (
            "", "unknown", "null", "[]", "{}"
        )

    return False


def add_evidence(
    conn,
    store_id,
    provider,
    source_place_id,
    field,
    value,
    quote,
    note,
):
    source = conn.execute(
        """
        SELECT source_record_id, source_url
        FROM place_sources
        WHERE tea_house_id = ?
          AND provider = ?
          AND source_place_id = ?
        """,
        (store_id, provider, source_place_id),
    ).fetchone()

    if source is None:
        raise ValueError(f"Source not found: {source_place_id}")

    source_id, source_url = source

    if not source_url:
        existing = conn.execute(
            """
            SELECT source_url
            FROM detail_evidence
            WHERE source_record_id = ?
              AND source_type = ?
              AND source_url IS NOT NULL
              AND TRIM(source_url) != ''
            LIMIT 1
            """,
            (source_id, provider),
        ).fetchone()

        source_url = existing[0] if existing else None

    if not source_url:
        raise ValueError(f"Source URL missing: {source_place_id}")

    duplicate = conn.execute(
        """
        SELECT 1
        FROM detail_evidence
        WHERE tea_house_id = ?
          AND source_record_id = ?
          AND field_name = ?
          AND observed_value = ?
        """,
        (store_id, source_id, field, value),
    ).fetchone()

    if duplicate:
        return

    conn.execute(
        """
        INSERT INTO detail_evidence (
            tea_house_id,
            source_record_id,
            field_name,
            observed_value,
            source_type,
            source_url,
            quote,
            reference_note,
            checked_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            store_id,
            source_id,
            field,
            value,
            provider,
            source_url,
            quote,
            note,
            CHECKED_AT,
        ),
    )


def fill_missing(conn, store_id, field, value):
    allowed_fields = {
        "menu",
        "closed_days",
        "reservation_available",
    }

    if field not in allowed_fields:
        raise ValueError(f"Unsupported field: {field}")

    row = conn.execute(
        f"""
        SELECT {field}
        FROM tea_house_details
        WHERE tea_house_id = ?
        """,
        (store_id,),
    ).fetchone()

    if row is None:
        raise ValueError(f"Details not found: {store_id}")

    if not is_missing(row[0]):
        print(f"PRESERVED: {store_id} | {field}")
        return

    conn.execute(
        f"""
        UPDATE tea_house_details
        SET {field} = ?,
            updated_at = ?
        WHERE tea_house_id = ?
        """,
        (value, CHECKED_AT, store_id),
    )

    print(f"UPDATED: {store_id} | {field} | {value}")


def enrich(conn):

    # 1. 아름다운차박물관: 메뉴
    overview = find_overview("130648")
    menu = ["전통차", "빙수", "가래떡구이"]

    if not all(item in overview for item in menu):
        raise ValueError("Museum menu evidence mismatch")

    menu_json = json.dumps(menu, ensure_ascii=False)

    fill_missing(conn, 122, "menu", menu_json)

    add_evidence(
        conn, 122, "tourapi", "130648",
        "menu", menu_json,
        "전통차 외에도 음료, 빙수, 가래떡구이",
        "Extracted from previously collected overview; partial menu.",
    )

    # 2. 호전다실: 차 시음 체험 예약
    overview = find_overview("2969267")
    quote = "예약은 네이버 예약으로 받고 있다"

    if quote not in overview:
        raise ValueError("Tea tasting reservation evidence mismatch")

    fill_missing(conn, 246, "reservation_available", "yes")

    add_evidence(
        conn, 246, "tourapi", "2969267",
        "reservation_available", "yes",
        quote,
        "Scope: tea tasting experience only. "
        "General visit reservation not verified.",
    )

    # 3. 차마시는뜰: 정기 휴무일 도출
    row = conn.execute(
        """
        SELECT opening_hours
        FROM tea_house_details
        WHERE tea_house_id = 68
        """
    ).fetchone()

    observations = json.loads(row[0])["observations"]

    observation = next(
        (
            item for item in observations
            if str(item.get("source_place_id")) == "13252"
            and re.search(
                r"수요일\s*[~～\-–]\s*월요일",
                item.get("text", ""),
            )
        ),
        None,
    )

    if observation is None:
        raise ValueError("Opening days evidence not found")

    closed_text = "화요일 (정기 운영 요일 기준 추론)"

    closed_days = json.dumps(
        {
            "observations": [
                {
                    "provider": "visitseoul",
                    "source_place_id": "13252",
                    "text": closed_text,
                }
            ]
        },
        ensure_ascii=False,
    )

    fill_missing(conn, 68, "closed_days", closed_days)

    add_evidence(
        conn, 68, "visitseoul", "13252",
        "closed_days", closed_text,
        observation["text"],
        "Derived from Wednesday-Monday opening schedule. "
        "Holiday closures remain unknown.",
    )

    # 4. 티테라피: 티클래스 예약 근거만 보강
    overview = find_overview("2782690")
    quote = "티클래스는 예약제로 운영된다"

    if quote not in overview:
        raise ValueError("Tea class reservation evidence mismatch")

    add_evidence(
        conn, 115, "tourapi", "2782690",
        "reservation_available",
        "티클래스 예약제",
        quote,
        "Scope: tea class only. "
        "Canonical reservation status remains unchanged.",
    )

    print("EVIDENCE ONLY: 115 | Tea Therapy")


def main():
    if not SOURCE_DB.is_file():
        raise FileNotFoundError(SOURCE_DB)

    if TARGET_DB.exists():
        raise FileExistsError(TARGET_DB)

    # 기존 DB를 보존하기 위한 SQLite snapshot
    with TARGET_DB.open("xb"):
        pass

    try:
        with closing(sqlite3.connect(
            SOURCE_DB.resolve().as_uri() + "?mode=ro",
            uri=True,
        )) as source:

            with closing(sqlite3.connect(TARGET_DB)) as target:
                source.backup(target)

        with closing(sqlite3.connect(TARGET_DB)) as conn:
            conn.execute("PRAGMA foreign_keys = ON")
            conn.execute("BEGIN")

            try:
                enrich(conn)

                integrity = conn.execute(
                    "PRAGMA integrity_check"
                ).fetchone()[0]

                violations = conn.execute(
                    "PRAGMA foreign_key_check"
                ).fetchall()

                if integrity != "ok" or violations:
                    raise RuntimeError("Database validation failed")

                conn.commit()

            except Exception:
                conn.rollback()
                raise

        print("\nTRANSACTION COMMITTED")
        print("Integrity check:", integrity)
        print("Foreign key violations:", len(violations))
        print("Original database modified: NO")
        print("API requests: 0")
        print("Output:", TARGET_DB)

    except Exception:
        TARGET_DB.unlink(missing_ok=True)
        raise


if __name__ == "__main__":
    main()