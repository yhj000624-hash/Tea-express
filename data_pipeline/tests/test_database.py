import sqlite3

import pytest

from data_pipeline.database.db_manager import (
    connect_db,
    SCHEMA_PATH,
)

# =====================================================
# Test Fixtures
# =====================================================

@pytest.fixture
def conn():
    """Create an isolated in-memory database for each test."""

    connection = connect_db(":memory:")

    try:
        schema = SCHEMA_PATH.read_text(
            encoding="utf-8-sig"
        )

        connection.executescript(schema)
        # yield : 테스트 함수에 데이터베이스 연결 객체를 전달하고, 테스트가 종료될 때까지 기다리는 역할
        yield connection
        

    finally:
        connection.close()

        # =====================================================
# Test Data Helpers
# =====================================================


def insert_tea_house(conn):
    """Insert a fictional tea house and return its ID."""

    # ?는 Placeholder로, SQL 문과 실제 데이터를 분리한다.
    cursor = conn.execute(
        """
        INSERT INTO tea_houses (
            name_ko,
            name_en,
            road_address,
            district,
            category
        )
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            "테스트 찻집",
            "Test Tea House",
            "테스트용 가상 주소",
            "종로구",
            "traditional_tea_house",
        ),
    )

    return cursor.lastrowid

def insert_source(
    conn,
    tea_house_id,
    provider="google_maps",
    source_place_id="TEST001",
    rating=4.5,
    review_count=10,
):
    """Insert a fictional provider record."""

    cursor = conn.execute(
        """
        INSERT INTO place_sources (
            tea_house_id,
            provider,
            source_place_id,
            source_name,
            rating,
            review_count,
            first_collected_at,
            last_collected_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            tea_house_id,
            provider,
            source_place_id,
            "Test Tea House",
            rating,
            review_count,
            "2026-12-25T10:00:00Z",
            "2026-12-25T10:00:00Z",
        ),
    )

    return cursor.lastrowid

# =====================================================
# Table and Canonical Record Tests
# =====================================================

# DB01
def test_tables_created(conn):

    rows = conn.execute(
        """
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
        AND name NOT LIKE 'sqlite_%'
        """
    ).fetchall()

    actual_tables = {
        row["name"] for row in rows
    }

    expected_tables = {
        "tea_houses",
        "place_sources",
        "tea_house_details",
        "collection_logs",
        "detail_evidence",
    }

    assert actual_tables == expected_tables

# DB02
def test_insert_valid_tea_house(conn):

    tea_house_id = insert_tea_house(conn)

    row = conn.execute(
        """
        SELECT *
        FROM tea_houses
        WHERE tea_house_id = ?
        """,
        (tea_house_id,),
    ).fetchone()

    assert row is not None
    assert row["name_ko"] == "테스트 찻집"
    assert row["district"] == "종로구"
    assert row["business_status"] == "unknown"

# DB03
def test_missing_business_name(conn):

    with pytest.raises(sqlite3.IntegrityError):

        conn.execute(
            """
            INSERT INTO tea_houses (road_address)
            VALUES (?)
            """,
            ("테스트용 가상 주소",),
        )

# DB04
def test_blank_business_name(conn):

    with pytest.raises(sqlite3.IntegrityError):

        conn.execute(
            """
            INSERT INTO tea_houses (
                name_ko,
                road_address
            )
            VALUES (?, ?)
            """,
            ("   ", "테스트용 가상 주소"),
        )

# DB05
def test_missing_location(conn):

    with pytest.raises(sqlite3.IntegrityError):

        conn.execute(
            """
            INSERT INTO tea_houses (name_ko)
            VALUES (?)
            """,
            ("테스트 찻집",),
        )

# DB06
def test_invalid_latitude(conn):

    with pytest.raises(sqlite3.IntegrityError):

        conn.execute(
            """
            INSERT INTO tea_houses (
                name_ko,
                latitude,
                longitude
            )
            VALUES (?, ?, ?)
            """,
            ("테스트 찻집", 100.0, 127.0),
        )

# DB07 : 주소가 이미 존재하더라도 위도만 입력하고 경도를 입력하지 않으면 거부되는지 확인하는 테스트
def test_incomplete_coordinates(conn):

    with pytest.raises(sqlite3.IntegrityError):

        conn.execute(
            """
            INSERT INTO tea_houses (
                name_ko,
                road_address,
                latitude
            )
            VALUES (?, ?, ?)
            """,
            (
                "테스트 찻집",
                "테스트용 가상 주소",
                37.5,
            ),
        )

# =====================================================
# Provider Record Tests : 4-4. Foreign Key 및 출처별 데이터 테스트
# =====================================================

# DB08
def test_invalid_foreign_key(conn):

    with pytest.raises(sqlite3.IntegrityError):

        insert_source(
            conn,
            tea_house_id=999,
        )

# DB09
def test_duplicate_provider_id(conn):

    tea_house_id = insert_tea_house(conn)

    insert_source(
        conn,
        tea_house_id,
        provider="google_maps",
        source_place_id="TEST001",
    )

    with pytest.raises(sqlite3.IntegrityError):

        insert_source(
            conn,
            tea_house_id,
            provider="google_maps",
            source_place_id="TEST001",
        )

# DB10
def test_same_id_different_providers(conn):

    tea_house_id = insert_tea_house(conn)

    insert_source(
        conn,
        tea_house_id,
        provider="google_maps",
        source_place_id="TEST001",
    )

    insert_source(
        conn,
        tea_house_id,
        provider="kakao_map",
        source_place_id="TEST001",
    )

    count = conn.execute(
        "SELECT COUNT(*) FROM place_sources"
    ).fetchone()[0]

    assert count == 2

# DB11
def test_invalid_rating(conn):

    tea_house_id = insert_tea_house(conn)

    with pytest.raises(sqlite3.IntegrityError):

        insert_source(
            conn,
            tea_house_id,
            rating=7.0,
        )

# DB12
def test_negative_review_count(conn):

    tea_house_id = insert_tea_house(conn)

    with pytest.raises(sqlite3.IntegrityError):

        insert_source(
            conn,
            tea_house_id,
            review_count=-5,
        )

# =====================================================
# Tea House Detail Tests : 상세 정보 및 결측값 테스트
# =====================================================

# DB13
def test_default_availability_status(conn):

    tea_house_id = insert_tea_house(conn)

    conn.execute(
        """
        INSERT INTO tea_house_details (tea_house_id)
        VALUES (?)
        """,
        (tea_house_id,),
    )

    row = conn.execute(
        """
        SELECT *
        FROM tea_house_details
        WHERE tea_house_id = ?
        """,
        (tea_house_id,),
    ).fetchone()

    assert row["english_menu"] == "unknown"
    assert row["english_speaking_staff"] == "unknown"
    assert row["english_tea_experience"] == "unknown"
    assert row["english_website"] == "unknown"
    assert row["reservation_available"] == "unknown"
    assert row["parking_available"] == "unknown"

# DB14
def test_invalid_availability_status(conn):

    tea_house_id = insert_tea_house(conn)

    with pytest.raises(sqlite3.IntegrityError):

        conn.execute(
            """
            INSERT INTO tea_house_details (
                tea_house_id,
                english_menu
            )
            VALUES (?, ?)
            """,
            (tea_house_id, "maybe"),
        )

# DB15
def test_price_without_currency(conn):

    tea_house_id = insert_tea_house(conn)

    with pytest.raises(sqlite3.IntegrityError):

        conn.execute(
            """
            INSERT INTO tea_house_details (
                tea_house_id,
                price_min,
                price_max
            )
            VALUES (?, ?, ?)
            """,
            (tea_house_id, 5000, 15000),
        )

# DB16
def test_invalid_price_range(conn):

    tea_house_id = insert_tea_house(conn)

    with pytest.raises(sqlite3.IntegrityError):

        conn.execute(
            """
            INSERT INTO tea_house_details (
                tea_house_id,
                price_min,
                price_max,
                currency
            )
            VALUES (?, ?, ?, ?)
            """,
            (tea_house_id, 15000, 5000, "KRW"),
        )

# DB17
def test_invalid_json(conn):

    tea_house_id = insert_tea_house(conn)

    with pytest.raises(sqlite3.IntegrityError):

        conn.execute(
            """
            INSERT INTO tea_house_details (
                tea_house_id,
                menu
            )
            VALUES (?, ?)
            """,
            (tea_house_id, "invalid JSON"),
        )

# =====================================================
# Evidence and Referential Integrity Tests
# =====================================================

# DB18
def test_online_evidence_without_url(conn):

    tea_house_id = insert_tea_house(conn)

    with pytest.raises(sqlite3.IntegrityError):

        conn.execute(
            """
            INSERT INTO detail_evidence (
                tea_house_id,
                field_name,
                observed_value,
                source_type,
                checked_at
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                tea_house_id,
                "english_menu",
                "yes",
                "official_website",
                "2026-12-25T10:00:00Z",
            ),
        )

# DB19
def test_valid_evidence(conn):

    tea_house_id = insert_tea_house(conn)

    cursor = conn.execute(
        """
        INSERT INTO detail_evidence (
            tea_house_id,
            field_name,
            observed_value,
            source_type,
            source_url,
            checked_at
        )
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            tea_house_id,
            "english_menu",
            "yes",
            "official_website",
            "https://example.com/menu",
            "2026-12-25T10:00:00Z",
        ),
    )

    row = conn.execute(
        """
        SELECT *
        FROM detail_evidence
        WHERE evidence_id = ?
        """,
        (cursor.lastrowid,),
    ).fetchone()

    assert row is not None
    assert row["observed_value"] == "yes"
    assert row["source_url"] == "https://example.com/menu"

# DB20
def test_delete_referenced_tea_house(conn):

    tea_house_id = insert_tea_house(conn)

    insert_source(conn, tea_house_id)

    with pytest.raises(sqlite3.IntegrityError):

        conn.execute(
            """
            DELETE FROM tea_houses
            WHERE tea_house_id = ?
            """,
            (tea_house_id,),
        )