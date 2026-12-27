import pytest

from data_pipeline.run_pipeline import run_pipeline

from data_pipeline.database.db_manager import connect_db


# =====================================================
# Fixtures
# =====================================================

@pytest.fixture
def test_db(tmp_path):

    return tmp_path / "pipeline_test.db"


# =====================================================
# Helper Functions
# =====================================================

def execute_demo(db_path):

    run_pipeline(
        mode="demo",
        region="서울 종로구",
        keyword="찻집",
        db_path=db_path
    )


def count_records(db_path, table):

    conn = connect_db(db_path)

    try:
        return conn.execute(
            f"SELECT COUNT(*) FROM {table}"
        ).fetchone()[0]

    finally:
        conn.close()


# =====================================================
# Test 1: End-to-End Execution
# =====================================================

def test_demo_pipeline(test_db):

    execute_demo(test_db)

    assert test_db.exists()

    assert count_records(
        test_db, "tea_houses"
    ) == 2

    assert count_records(
        test_db, "place_sources"
    ) == 3

    assert count_records(
        test_db, "collection_logs"
    ) == 3


# =====================================================
# Test 2: Repeated Execution
# =====================================================

def test_repeated_execution(test_db):

    execute_demo(test_db)
    execute_demo(test_db)

    assert count_records(
        test_db, "tea_houses"
    ) == 2

    assert count_records(
        test_db, "place_sources"
    ) == 3

    assert count_records(
        test_db, "collection_logs"
    ) == 6


# =====================================================
# Test 3: Fused Information
# =====================================================

def test_fused_information(test_db):

    execute_demo(test_db)

    conn = connect_db(test_db)

    try:

        row = conn.execute(
            """
            SELECT phone, business_status
            FROM tea_houses
            WHERE name_ko = ?
            """,
            ("가상찻집",)
        ).fetchone()

        assert row is not None

        assert row["phone"] == "02-0000-0000"

        assert row["business_status"] == (
            "operational"
        )

    finally:
        conn.close()


# =====================================================
# Test 4: Source Preservation
# =====================================================

def test_source_preservation(test_db):

    execute_demo(test_db)

    conn = connect_db(test_db)

    try:

        rows = conn.execute(
            """
            SELECT ps.provider
            FROM place_sources AS ps
            JOIN tea_houses AS th
                ON ps.tea_house_id = th.tea_house_id
            WHERE th.name_ko = ?
            """,
            ("가상찻집",)
        ).fetchall()

        providers = {
            row["provider"] for row in rows
        }

        assert providers == {
            "kakao_map",
            "google_maps"
        }

    finally:
        conn.close()


# =====================================================
# Test 5: Invalid Execution Mode
# =====================================================

def test_invalid_mode(test_db):

    with pytest.raises(
        ValueError,
        match="Unsupported mode"
    ):

        run_pipeline(
            mode="invalid",
            region="서울 종로구",
            keyword="찻집",
            db_path=test_db
        )

    assert not test_db.exists()