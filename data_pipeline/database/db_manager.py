import sqlite3  # SQLite 데이터베이스를 사용할 수 있게 해주는 기본 라이브러리
import re

from pathlib import Path
from datetime import datetime, timezone
from typing import Any

# =====================================================
# Database Configuration
# =====================================================

BASE_DIR = Path(__file__).resolve().parents[1] # [1]두 단계 위 폴더

DB_PATH = BASE_DIR / "database" / "tea_express.db"

SCHEMA_PATH = BASE_DIR / "schema" / "schema.sql"


# =====================================================
# Database Connection
# =====================================================

def connect_db(db_path=DB_PATH):
    """Create and return a SQLite database connection."""

    conn = sqlite3.connect(db_path)

    conn.execute("PRAGMA foreign_keys = ON")

    conn.row_factory = sqlite3.Row

    return conn


# =====================================================
# Database Initialization
# =====================================================

def initialize_db(db_path=DB_PATH):
    """Initialize the database using the SQL schema."""

    conn = connect_db(db_path)

    try:
        schema = SCHEMA_PATH.read_text(
            encoding="utf-8-sig"
        )

        conn.executescript(schema)

        conn.commit()

        print("Database initialized successfully.")

    except sqlite3.Error as error:
        conn.rollback()

        print(f"Database initialization failed: {error}")

        raise

    finally:
        conn.close()


# =====================================================
# Database Inspection
# =====================================================

def get_table_names(db_path=DB_PATH):
    """Return all user-defined database table names."""

    conn = connect_db(db_path)

    try:
        cursor = conn.execute(
            """
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
            AND name NOT LIKE 'sqlite_%'
            ORDER BY name
            """
        )

        return [row["name"] for row in cursor.fetchall()]

    finally:
        conn.close()

# =====================================================
# Database Loading
# =====================================================

def find_existing_tea_house(
    conn: sqlite3.Connection,
    sources: list[dict[str, Any]]
) -> int | None:
    """Find an existing tea house using provider IDs."""

    existing_ids = set()

    for source in sources:

        row = conn.execute(
            """
            SELECT tea_house_id
            FROM place_sources
            WHERE provider = ?
              AND source_place_id = ?
            """,
            (
                source["provider"],
                source["source_place_id"]
            )
        ).fetchone()

        if row is not None:
            existing_ids.add(row["tea_house_id"])

    if len(existing_ids) > 1:

        raise ValueError(
            "Sources belong to different existing tea houses."
        )

    if existing_ids:
        return next(iter(existing_ids))

    return None

# 3-1. 기존 매장 검색
def prepare_tea_house(
    record: dict[str, Any]
) -> dict[str, Any]:
    """Convert a fused record into canonical DB fields."""

    name = record["name"]

    contains_korean = bool(
        re.search(r"[가-힣ㄱ-ㅎㅏ-ㅣ]", name)
    )

    return {
        "name_ko": name if contains_korean else None,
        "name_en": None if contains_korean else name,
        "road_address": record.get("road_address"),
        "jibun_address": record.get("jibun_address"),
        "latitude": record.get("latitude"),
        "longitude": record.get("longitude"),
        "phone": record.get("phone"),
        "category": "unknown",
        "district": record.get("district"),
        "business_status": record.get(
            "business_status", "unknown"
        )
    }

# 3-2. 통합 매장 정보 변환
def insert_tea_house(
    conn: sqlite3.Connection,
    record: dict[str, Any]
) -> int:
    """Insert a new canonical tea house."""

    data = prepare_tea_house(record)

    cursor = conn.execute(
        """
        INSERT INTO tea_houses (
            name_ko,
            name_en,
            road_address,
            jibun_address,
            latitude,
            longitude,
            phone,
            category,
            district,
            business_status
        )
        VALUES (
            :name_ko,
            :name_en,
            :road_address,
            :jibun_address,
            :latitude,
            :longitude,
            :phone,
            :category,
            :district,
            :business_status
        )
        """,
        data
    )

    return cursor.lastrowid

# 3-3. 새로운 매장 저장
def update_tea_house(
    conn: sqlite3.Connection,
    tea_house_id: int,
    record: dict[str, Any]
) -> None:
    """Update an existing canonical tea house."""

    data = prepare_tea_house(record)

    data["tea_house_id"] = tea_house_id

    conn.execute(
        """
        UPDATE tea_houses
        SET
            name_ko = COALESCE(:name_ko, name_ko),
            name_en = COALESCE(:name_en, name_en),

            road_address = COALESCE(
                :road_address, road_address
            ),

            jibun_address = COALESCE(
                :jibun_address, jibun_address
            ),

            latitude = CASE
                WHEN :latitude IS NOT NULL
                 AND :longitude IS NOT NULL
                THEN :latitude
                ELSE latitude
            END,

            longitude = CASE
                WHEN :latitude IS NOT NULL
                 AND :longitude IS NOT NULL
                THEN :longitude
                ELSE longitude
            END,

            phone = COALESCE(:phone, phone),

            district = COALESCE(:district, district),

            business_status = :business_status,

            updated_at = strftime(
                '%Y-%m-%dT%H:%M:%SZ', 'now'
            )

        WHERE tea_house_id = :tea_house_id
        """,
        data
    )

#3-4. 기존 매장 업데이트
def upsert_place_source(
    conn: sqlite3.Connection,
    tea_house_id: int,
    source: dict[str, Any]
) -> int:
    """Insert or update a provider-specific record."""

    collected_at = datetime.fromisoformat(
        source["collected_at"]
    )

    if collected_at.utcoffset() is None:
        raise ValueError("Timestamp must include timezone.")

    collected_at = collected_at.astimezone(
        timezone.utc
    ).isoformat(timespec="microseconds")

    fields = [
        "provider",
        "source_place_id",
        "source_name",
        "source_address",
        "source_latitude",
        "source_longitude",
        "source_phone",
        "source_category",
        "source_business_status",
        "rating",
        "review_count",
        "source_url",
        "source_website_url"
    ]

    data = {
        field: source.get(field)
        for field in fields
    }

    data["tea_house_id"] = tea_house_id
    data["collected_at"] = collected_at

    conn.execute(
        """
        INSERT INTO place_sources (
            tea_house_id,
            provider,
            source_place_id,
            source_name,
            source_address,
            source_latitude,
            source_longitude,
            source_phone,
            source_category,
            source_business_status,
            rating,
            review_count,
            source_url,
            source_website_url,
            first_collected_at,
            last_collected_at
        )
        VALUES (
            :tea_house_id,
            :provider,
            :source_place_id,
            :source_name,
            :source_address,
            :source_latitude,
            :source_longitude,
            :source_phone,
            :source_category,
            :source_business_status,
            :rating,
            :review_count,
            :source_url,
            :source_website_url,
            :collected_at,
            :collected_at
        )

        ON CONFLICT(provider, source_place_id)
        DO UPDATE SET

            source_name = excluded.source_name,
            source_address = excluded.source_address,
            source_latitude = excluded.source_latitude,
            source_longitude = excluded.source_longitude,
            source_phone = excluded.source_phone,
            source_category = excluded.source_category,

            source_business_status =
                excluded.source_business_status,

            rating = excluded.rating,
            review_count = excluded.review_count,
            source_url = excluded.source_url,

            source_website_url =
                excluded.source_website_url,

            last_collected_at =
                excluded.last_collected_at

        WHERE excluded.last_collected_at
              >= place_sources.last_collected_at

        """,
        data
    )

    row = conn.execute(
        """
        SELECT source_record_id
        FROM place_sources
        WHERE provider = ?
          AND source_place_id = ?
        """,
        (
            source["provider"],
            source["source_place_id"]
        )
    ).fetchone()

    return row["source_record_id"]

#3-5. 출처별 데이터 Upsert
def insert_collection_log(
    conn: sqlite3.Connection,
    source_record_id: int,
    search_keyword: str,
    search_region: str,
    collected_at: str,
    run_id: str,
    collection_method: str = "api"
) -> None:
    """Record the collection history."""

    conn.execute(
        """
        INSERT INTO collection_logs (
            source_record_id,
            search_keyword,
            search_region,
            collected_at,
            collection_method,
            run_id
        )
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            source_record_id,
            search_keyword,
            search_region,
            collected_at,
            collection_method,
            run_id
        )
    )

# 3-6. 수집 이력 저장
def save_fused_record(
    conn: sqlite3.Connection,
    record: dict[str, Any],
    search_keyword: str,
    search_region: str,
    run_id: str,
    collection_method: str = "api"
) -> int:
    """Save a canonical record and its source records."""

    sources = record["sources"]

    if not sources:
        raise ValueError("Source records are required.")

    tea_house_id = find_existing_tea_house(
        conn,
        sources
    )

    if tea_house_id is None:

        tea_house_id = insert_tea_house(
            conn,
            record
        )

    else:

        update_tea_house(
            conn,
            tea_house_id,
            record
        )

    for source in sources:

        source_record_id = upsert_place_source(
            conn,
            tea_house_id,
            source
        )

        insert_collection_log(
            conn,
            source_record_id,
            search_keyword,
            search_region,
            source["collected_at"],
            run_id,
            collection_method
        )

    return tea_house_id

#3-7. 전체 저장 함수
def save_fused_records(
    records: list[dict[str, Any]],
    search_keyword: str,
    search_region: str,
    run_id: str,
    *,
    db_path,
    collection_method: str = "api"
) -> list[int]:
    """Save fused records within a single transaction."""

    conn = connect_db(db_path)

    try:

        conn.execute("BEGIN IMMEDIATE")

        tea_house_ids = []

        for record in records:

            tea_house_id = save_fused_record(
                conn,
                record,
                search_keyword,
                search_region,
                run_id,
                collection_method
            )

            tea_house_ids.append(tea_house_id)

        conn.commit()

        return tea_house_ids

    except Exception:

        conn.rollback()

        raise

    finally:

        conn.close()

# =====================================================
# Main Execution
# =====================================================

if __name__ == "__main__":

    initialize_db()

    print(f"\nDatabase path: {DB_PATH}")

    print("\nCreated tables:")

    for table in get_table_names():
        print(f"- {table}")
