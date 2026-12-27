import pytest

from data_pipeline.preprocessing.data_fusion import (
    source_key,
    remove_source_duplicates,
    group_records,
    first_available,
    resolve_business_status,
    fuse_group,
    fuse_records
)

@pytest.fixture
def kakao_record():

    return {
        "provider": "kakao_map",
        "source_place_id": "K001",
        "source_name": "가상찻집",
        "source_address": "서울 종로구 가상길 10",
        "source_phone": "02-0000-0000",
        "source_latitude": 37.57,
        "source_longitude": 126.98,
        "source_business_status": "unknown"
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

# ----------------------------------------
# Source-level deduplication
# ----------------------------------------

def test_source_key(kakao_record):

    assert source_key(kakao_record) == (
        "kakao_map",
        "K001"
    )

def test_remove_source_duplicates(kakao_record):

    updated = {
        **kakao_record,
        "source_phone": "02-1111-1111"
    }

    results = remove_source_duplicates([
        kakao_record,
        updated
    ])

    assert len(results) == 1
    assert results[0]["source_phone"] == "02-1111-1111"

# ----------------------------------------
# Grouping
# ----------------------------------------

def test_matching_group(kakao_record, google_record):

    groups = group_records([
        kakao_record,
        google_record
    ])

    assert len(groups) == 1
    assert len(groups[0]) == 2

def test_different_stores(kakao_record, google_record):

    google_record["source_name"] = "다른 커피 전문점"

    groups = group_records([
        kakao_record,
        google_record
    ])

    assert len(groups) == 2

def test_same_provider_different_ids(kakao_record):

    another = {
        **kakao_record,
        "source_place_id": "K002"
    }

    groups = group_records([
        kakao_record,
        another
    ])

    assert len(groups) == 2

def test_ambiguous_matching(kakao_record, google_record):

    another = {
        **kakao_record,
        "source_place_id": "K002"
    }

    groups = group_records([
        kakao_record,
        another,
        google_record
    ])

    assert len(groups) == 3

# ----------------------------------------
# Field-level fusion
# ----------------------------------------

def test_first_available():

    records = [
        {"phone": None},
        {"phone": ""},
        {"phone": "02-0000-0000"}
    ]

    assert first_available(
        records,
        "phone"
    ) == "02-0000-0000"

def test_known_business_status(
    kakao_record,
    google_record
):

    assert resolve_business_status([
        kakao_record,
        google_record
    ]) == "operational"

def test_conflicting_business_status(
    kakao_record,
    google_record
):

    kakao_record["source_business_status"] = (
        "permanently_closed"
    )

    assert resolve_business_status([
        kakao_record,
        google_record
    ]) == "unknown"

def test_all_unknown_status(kakao_record):

    assert resolve_business_status([
        kakao_record
    ]) == "unknown"

def test_fuse_group(kakao_record, google_record):

    result = fuse_group([
        google_record,
        kakao_record
    ])

    assert result["name"] == "가상찻집"
    assert result["phone"] == "02-0000-0000"
    assert result["business_status"] == "operational"
    assert result["source_count"] == 2
    assert len(result["sources"]) == 2

def test_coordinate_pair(kakao_record, google_record):

    kakao_record["source_longitude"] = None

    google_record["source_latitude"] = 37.58
    google_record["source_longitude"] = 126.99

    result = fuse_group([
        kakao_record,
        google_record
    ])

    assert result["latitude"] == 37.58
    assert result["longitude"] == 126.99

def test_empty_group():

    with pytest.raises(ValueError):

        fuse_group([])

# ----------------------------------------
# Batch fusion
# ----------------------------------------

def test_batch_fusion(kakao_record, google_record):

    another = {
        **kakao_record,
        "source_place_id": "K002",
        "source_name": "다른 찻집",
        "source_latitude": 37.60
    }

    results = fuse_records([
        kakao_record,
        google_record,
        another
    ])

    assert len(results) == 2

    assert sorted(
        result["source_count"]
        for result in results
    ) == [1, 2]

def test_empty_records():

    assert fuse_records([]) == []