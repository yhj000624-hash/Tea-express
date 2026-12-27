import pytest

from data_pipeline.preprocessing.deduplicator import (
    normalize_text,
    text_similarity,
    normalize_phone,
    phone_similarity,
    haversine_distance,
    compare_records
)

# ----------------------------------------
# Test fixtures
# ----------------------------------------

@pytest.fixture
def kakao_record():

    return {
        "provider": "kakao_map",
        "source_place_id": "K001",
        "source_name": "가상찻집",
        "source_address": "서울 종로구 가상길 10",
        "source_phone": "02-0000-0000",
        "source_latitude": 37.57,
        "source_longitude": 126.98
    }

@pytest.fixture
def google_record(kakao_record):

    return {
        **kakao_record,
        "provider": "google_maps",
        "source_place_id": "G001"
    }

# ----------------------------------------
# Text comparison
# ----------------------------------------

def test_normalize_text():

    assert normalize_text(" 가상 찻집! ") == "가상찻집"
    assert normalize_text("Tea House") == "teahouse"

def test_identical_name():

    assert text_similarity(
        "가상찻집",
        "가상 찻집"
    ) == 1.0

def test_missing_text():

    assert text_similarity(
        "가상찻집",
        None
    ) is None

# ----------------------------------------
# Phone comparison
# ----------------------------------------

def test_normalize_phone():

    assert normalize_phone(
        "+82-2-0000-0000"
    ) == "0200000000"

    assert normalize_phone(
        "02-0000-0000"
    ) == "0200000000"

def test_different_phone():

    assert phone_similarity(
        "02-0000-0000",
        "02-1111-1111"
    ) == 0.0

# ----------------------------------------
# Geographic distance
# ----------------------------------------

def test_identical_coordinates():

    distance = haversine_distance(
        37.57, 126.98,
        37.57, 126.98
    )

    assert distance == pytest.approx(0.0)

def test_geographic_distance():

    distance = haversine_distance(
        37.57, 126.98,
        37.571, 126.98
    )

    assert distance == pytest.approx(
        111.2,
        abs=0.5
    )

# ----------------------------------------
# Matching tests
# ----------------------------------------

def test_exact_match(kakao_record, google_record):

    result = compare_records(
        kakao_record,
        google_record
    )

    assert result["score"] == 1.0
    assert result["coverage"] == 1.0
    assert result["is_match"] is True

def test_missing_phone(kakao_record, google_record):

    google_record["source_phone"] = None

    result = compare_records(
        kakao_record,
        google_record
    )

    assert result["score"] == 1.0
    assert result["coverage"] == 0.8
    assert result["similarities"]["phone"] is None
    assert result["is_match"] is True

def test_phone_conflict(kakao_record, google_record):

    google_record["source_phone"] = "02-1111-1111"

    result = compare_records(
        kakao_record,
        google_record
    )

    assert "phone_mismatch" in result["conflicts"]
    assert result["is_match"] is False

def test_coordinate_conflict(
    kakao_record,
    google_record
):

    google_record["source_latitude"] = 37.60

    result = compare_records(
        kakao_record,
        google_record
    )

    assert "coordinate_mismatch" in result["conflicts"]
    assert result["is_match"] is False

def test_insufficient_coverage(
    kakao_record,
    google_record
):

    google_record["source_phone"] = None
    google_record["source_latitude"] = None
    google_record["source_longitude"] = None

    result = compare_records(
        kakao_record,
        google_record
    )

    assert result["score"] == 1.0
    assert result["coverage"] == 0.65
    assert result["is_match"] is False

def test_different_name(
    kakao_record,
    google_record
):

    google_record["source_name"] = "행복한 커피 전문점"

    result = compare_records(
        kakao_record,
        google_record
    )

    assert result["is_match"] is False

def test_no_available_evidence():

    result = compare_records({}, {})

    assert result["score"] == 0.0
    assert result["coverage"] == 0.0
    assert result["is_match"] is False