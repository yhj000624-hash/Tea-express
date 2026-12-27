import pytest

from data_pipeline.preprocessing.validator import (
    validate_record,
    validate_records
)

@pytest.fixture
def valid_record():

    return {
        "provider": "kakao_map",
        "source_place_id": "K001",
        "source_name": "가상찻집",
        "source_address": "서울 종로구 가상길 10",
        "source_latitude": 37.57,
        "source_longitude": 126.98,
        "source_business_status": "unknown",
        "collected_at": "2026-12-26T12:00:00+00:00"
    }

def test_valid_record(valid_record):

    assert validate_record(valid_record) == []

def test_invalid_provider(valid_record):

    valid_record["provider"] = "invalid"

    assert "invalid_provider" in validate_record(
        valid_record
    )

def test_missing_place_id(valid_record):

    valid_record["source_place_id"] = None

    assert "missing_source_place_id" in validate_record(
        valid_record
    )

def test_missing_name(valid_record):

    valid_record["source_name"] = " "

    assert "missing_source_name" in validate_record(
        valid_record
    )

def test_address_only(valid_record):

    valid_record["source_latitude"] = None
    valid_record["source_longitude"] = None

    assert validate_record(valid_record) == []

def test_coordinates_only(valid_record):

    valid_record["source_address"] = None

    assert validate_record(valid_record) == []

def test_missing_location(valid_record):

    valid_record["source_address"] = None
    valid_record["source_latitude"] = None
    valid_record["source_longitude"] = None

    assert "missing_location" in validate_record(
        valid_record
    )

def test_invalid_coordinates(valid_record):

    valid_record["source_latitude"] = 100

    assert "invalid_coordinates" in validate_record(
        valid_record
    )

def test_invalid_business_status(valid_record):

    valid_record["source_business_status"] = "invalid"

    assert "invalid_business_status" in validate_record(
        valid_record
    )

def test_invalid_timestamp(valid_record):

    valid_record["collected_at"] = "invalid"

    assert "invalid_timestamp" in validate_record(
        valid_record
    )

def test_invalid_timezone(valid_record):

    valid_record["collected_at"] = (
        "2026-12-26T12:00:00+09:00"
    )

    assert "invalid_timestamp_timezone" in validate_record(
        valid_record
    )

def test_batch_validation(valid_record):

    invalid_record = valid_record.copy()
    invalid_record["source_name"] = None

    valid, invalid = validate_records([
        valid_record,
        invalid_record
    ])

    assert len(valid) == 1
    assert len(invalid) == 1

    assert "missing_source_name" in invalid[0]["errors"]