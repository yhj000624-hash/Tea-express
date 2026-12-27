import sqlite3

import pytest

from data_pipeline.database.db_manager import (
    initialize_db,
    connect_db,
    save_fused_records
)

from data_pipeline.preprocessing.data_fusion import (
    fuse_records
)

# =====================================================
# Fixtures
# =====================================================

@pytest.fixture
def test_db(tmp_path):
    """Create an isolated temporary database."""

    db_path = tmp_path / "test_tea_express.db"

    initialize_db(db_path)

    return db_path

@pytest.fixture
def kakao_record():

    return {
        "provider": "kakao_map",
        "source_place_id": "K001",
        "source_name": "가상찻집",
        "source_address": "서울 종로구 가상길 10",
        "source_latitude": 37.57,
        "source_longitude": 126.98,
        "source_phone": "02-0000-0000",
        "source_category": None,
        "source_business_status": "unknown",
        "rating": None,
        "review_count": None,
        "source_url": None,
        "source_website_url": None,
        "collected_at": "2026-12-27T10:00:00+00:00"
    }

@pytest.fixture
def google_record(kakao_record):

    return {
        **kakao_record,
        "provider": "google_maps",
        "source_place_id": "G001",
        "source_name": "가상 찻집",
        "source_phone": None,
        "source_business_status": "operational"
    }

# =====================================================
# Helper Functions
# =====================================================

def save_records(records, db_path, run_id="test_run"):

    fused = fuse_records(records)

    return save_fused_records(
        records=fused,
        search_keyword="찻집",
        search_region="종로구",
        run_id=run_id,
        db_path=db_path,
        collection_method="manual"
    )

def fetch_all(db_path, query, parameters=()):

    conn = connect_db(db_path)

    try:
        return conn.execute(
            query,
            parameters
        ).fetchall()

    finally:
        conn.close()

# =====================================================
# Test 1: Insert
# =====================================================

def test_insert_tea_house(test_db, kakao_record):

    ids = save_records(
        [kakao_record],
        test_db
    )

    rows = fetch_all(
        test_db,
        "SELECT * FROM tea_houses"
    )

    assert len(ids) == 1
    assert len(rows) == 1
    assert rows[0]["name_ko"] == "가상찻집"
    assert rows[0]["phone"] == "02-0000-0000"

# =====================================================
# Test 2: Source Linking
# =====================================================

def test_source_linking(
    test_db,
    kakao_record,
    google_record
):

    ids = save_records(
        [kakao_record, google_record],
        test_db
    )

    sources = fetch_all(
        test_db,
        "SELECT * FROM place_sources"
    )

    assert len(ids) == 1
    assert len(sources) == 2

    assert all(
        row["tea_house_id"] == ids[0]
        for row in sources
    )

# =====================================================
# Test 3: Upsert
# =====================================================

def test_upsert_no_duplicates(
    test_db,
    kakao_record
):

    first_ids = save_records(
        [kakao_record],
        test_db,
        "run_001"
    )

    second_ids = save_records(
        [kakao_record],
        test_db,
        "run_002"
    )

    houses = fetch_all(
        test_db,
        "SELECT * FROM tea_houses"
    )

    sources = fetch_all(
        test_db,
        "SELECT * FROM place_sources"
    )

    assert first_ids == second_ids
    assert len(houses) == 1
    assert len(sources) == 1

# =====================================================
# Test 4: Update
# =====================================================

def test_update_phone(test_db, kakao_record):

    save_records([kakao_record], test_db)

    updated = {
        **kakao_record,
        "source_phone": "02-1111-1111",
        "collected_at": "2026-12-27T11:00:00+00:00"
    }

    save_records(
        [updated],
        test_db,
        "run_002"
    )

    houses = fetch_all(
        test_db,
        "SELECT phone FROM tea_houses"
    )

    sources = fetch_all(
        test_db,
        "SELECT source_phone FROM place_sources"
    )

    assert houses[0]["phone"] == "02-1111-1111"

    assert sources[0]["source_phone"] == (
        "02-1111-1111"
    )

# =====================================================
# Test 5: Missing Value Preservation
# =====================================================

def test_preserve_existing_phone(
    test_db,
    kakao_record
):

    save_records([kakao_record], test_db)

    updated = {
        **kakao_record,
        "source_phone": None,
        "collected_at": "2026-12-27T11:00:00+00:00"
    }

    save_records(
        [updated],
        test_db,
        "run_002"
    )

    rows = fetch_all(
        test_db,
        "SELECT phone FROM tea_houses"
    )

    assert rows[0]["phone"] == "02-0000-0000"

# =====================================================
# Test 6: Collection Logs
# =====================================================

def test_collection_logs(
    test_db,
    kakao_record
):

    save_records(
        [kakao_record],
        test_db,
        "run_001"
    )

    save_records(
        [kakao_record],
        test_db,
        "run_002"
    )

    logs = fetch_all(
        test_db,
        "SELECT * FROM collection_logs"
    )

    assert len(logs) == 2

    assert {
        row["run_id"] for row in logs
    } == {"run_001", "run_002"}

# =====================================================
# Test 7: Existing Identity Conflict
# =====================================================

def test_identity_conflict(
    test_db,
    kakao_record,
    google_record
):

    save_records([kakao_record], test_db)

    save_records([google_record], test_db)

    with pytest.raises(
        ValueError,
        match="different existing tea houses"
    ):

        save_records(
            [kakao_record, google_record],
            test_db
        )

    houses = fetch_all(
        test_db,
        "SELECT * FROM tea_houses"
    )

    assert len(houses) == 2

# =====================================================
# Test 8: Transaction Rollback
# =====================================================

def test_transaction_rollback(
    test_db,
    kakao_record
):

    valid_record = fuse_records(
        [kakao_record]
    )[0]

    invalid_source = {
        **kakao_record,
        "source_place_id": "K002",
        "provider": "invalid_provider"
    }

    invalid_record = {
        **valid_record,
        "sources": [invalid_source]
    }

    with pytest.raises(sqlite3.IntegrityError):

        save_fused_records(
            records=[
                valid_record,
                invalid_record
            ],
            search_keyword="찻집",
            search_region="종로구",
            run_id="rollback_test",
            db_path=test_db,
            collection_method="manual"
        )

    for table in [
        "tea_houses",
        "place_sources",
        "collection_logs"
    ]:

        rows = fetch_all(
            test_db,
            f"SELECT * FROM {table}"
        )

        assert len(rows) == 0