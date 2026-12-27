import pytest

from data_pipeline.preprocessing.normalizer import (
    clean_string,
    to_float,
    normalize_coordinates,
    normalize_kakao,
    normalize_google,
    normalize_records
)


COLLECTED_AT = "2026-12-26T12:00:00+00:00"


# ----------------------------------------
# Basic cleaning and type conversion
# ----------------------------------------

def test_clean_string():

    assert clean_string(" 가상찻집 ") == "가상찻집"


def test_missing_string():

    assert clean_string("") is None
    assert clean_string("   ") is None
    assert clean_string(None) is None
    assert clean_string(123) is None


def test_to_float():

    assert to_float("37.57") == 37.57
    assert to_float(126) == 126.0


def test_invalid_float():

    assert to_float("invalid") is None
    assert to_float(None) is None
    assert to_float(True) is None
    assert to_float("nan") is None
    assert to_float("inf") is None


# ----------------------------------------
# Coordinate validation
# ----------------------------------------

def test_valid_coordinates():

    assert normalize_coordinates(
        "37.57", "126.98"
    ) == (37.57, 126.98)


def test_invalid_coordinates():

    assert normalize_coordinates(
        100, 126.98
    ) == (None, None)

    assert normalize_coordinates(
        37.57, 200
    ) == (None, None)


def test_missing_coordinate():

    assert normalize_coordinates(
        None, 126.98
    ) == (None, None)


# ----------------------------------------
# Kakao normalization
# ----------------------------------------

def test_normalize_kakao():

    raw = {
        "id": "K001",
        "place_name": " 가상찻집 ",
        "road_address_name": "서울 종로구 가상길 10",
        "address_name": "서울 종로구 가상동 1",
        "x": "126.98",
        "y": "37.57",
        "phone": "02-0000-0000",
        "category_name": "카페 > 전통찻집",
        "place_url": "https://example.com/k001"
    }

    result = normalize_kakao(raw, COLLECTED_AT)

    assert result["provider"] == "kakao_map"
    assert result["source_place_id"] == "K001"
    assert result["source_name"] == "가상찻집"

    assert result["source_address"] == (
        "서울 종로구 가상길 10"
    )

    assert result["source_latitude"] == 37.57
    assert result["source_longitude"] == 126.98
    assert result["source_phone"] == "02-0000-0000"
    assert result["source_business_status"] == "unknown"
    assert result["rating"] is None
    assert result["collected_at"] == COLLECTED_AT


def test_kakao_address_fallback():

    raw = {
        "road_address_name": "",
        "address_name": "서울 종로구 가상동 1"
    }

    result = normalize_kakao(raw, COLLECTED_AT)

    assert result["source_address"] == (
        "서울 종로구 가상동 1"
    )


# ----------------------------------------
# Google normalization
# ----------------------------------------

def test_normalize_google():

    raw = {
        "id": "G001",
        "displayName": {
            "text": "가상찻집"
        },
        "formattedAddress": "서울 종로구 가상길 10",
        "location": {
            "latitude": 37.57,
            "longitude": 126.98
        },
        "primaryType": "cafe",
        "businessStatus": "OPERATIONAL",
        "googleMapsUri": "https://example.com/g001"
    }

    result = normalize_google(raw, COLLECTED_AT)

    assert result["provider"] == "google_maps"
    assert result["source_place_id"] == "G001"
    assert result["source_name"] == "가상찻집"
    assert result["source_latitude"] == 37.57
    assert result["source_longitude"] == 126.98
    assert result["source_category"] == "cafe"
    assert result["source_business_status"] == "operational"
    assert result["source_phone"] is None
    assert result["rating"] is None
    assert result["collected_at"] == COLLECTED_AT


def test_google_status_mapping():

    cases = {
        "OPERATIONAL": "operational",
        "CLOSED_TEMPORARILY": "temporarily_closed",
        "CLOSED_PERMANENTLY": "permanently_closed",
        "INVALID": "unknown",
        None: "unknown"
    }

    for raw_status, expected in cases.items():

        result = normalize_google(
            {"businessStatus": raw_status},
            COLLECTED_AT
        )

        assert result["source_business_status"] == expected


def test_google_missing_values():

    result = normalize_google({}, COLLECTED_AT)

    assert result["source_place_id"] is None
    assert result["source_name"] is None
    assert result["source_address"] is None
    assert result["source_latitude"] is None
    assert result["source_longitude"] is None
    assert result["source_business_status"] == "unknown"


# ----------------------------------------
# Batch normalization
# ----------------------------------------

def test_normalize_records():

    records = [
        {"id": "K001", "place_name": "가상찻집 A"},
        {"id": "K002", "place_name": "가상찻집 B"}
    ]

    results = normalize_records(
        "kakao_map",
        records,
        COLLECTED_AT
    )

    assert len(results) == 2
    assert results[0]["source_place_id"] == "K001"
    assert results[1]["source_place_id"] == "K002"


def test_unsupported_provider():

    with pytest.raises(
        ValueError,
        match="Unsupported provider"
    ):

        normalize_records(
            "unsupported",
            [],
            COLLECTED_AT
        )