from datetime import datetime, timezone
from math import isfinite
from typing import Any

#문자열 정리 및 결측값 정리
def clean_string(value: Any) -> str | None:
    """Remove surrounding whitespace and handle missing values."""

    if not isinstance(value, str):
        return None

    value = value.strip()

    return value or None

# 안전한 숫자 타입 변환
def to_float(value: Any) -> float | None:
    """Convert a valid numeric value to float."""

    if isinstance(value, bool):
        return None

    try:
        number = float(value)

        if not isfinite(number):
            return None

        return number

    except (TypeError, ValueError, OverflowError):
        return None

# 좌표 변환 및 유효 범위 검사 
def normalize_coordinates(
    latitude: Any,
    longitude: Any
) -> tuple[float | None, float | None]:

    lat = to_float(latitude)
    lng = to_float(longitude)

    if lat is None or lng is None:
        return None, None

    if not (-90 <= lat <= 90):
        return None, None

    if not (-180 <= lng <= 180):
        return None, None

    return lat, lng

#kakao 필드 표준화
def normalize_kakao(
    raw: dict[str, Any],
    collected_at: str
) -> dict[str, Any]:

    lat, lng = normalize_coordinates(
        raw.get("y"),
        raw.get("x")
    )

    address = (
        clean_string(raw.get("road_address_name"))
        or clean_string(raw.get("address_name"))
    )

    return {
        "provider": "kakao_map",
        "source_place_id": clean_string(raw.get("id")),
        "source_name": clean_string(raw.get("place_name")),
        "source_address": address,
        "source_latitude": lat,
        "source_longitude": lng,
        "source_phone": clean_string(raw.get("phone")),
        "source_category": clean_string(
            raw.get("category_name")
        ),
        "source_business_status": "unknown",
        "rating": None,
        "review_count": None,
        "source_url": clean_string(raw.get("place_url")),
        "source_website_url": None,
        "collected_at": collected_at
    }

# Google 필드 표준화
def normalize_google(
    raw: dict[str, Any],
    collected_at: str
) -> dict[str, Any]:

    location = raw.get("location") or {}
    display_name = raw.get("displayName") or {}

    if not isinstance(location, dict):
        location = {}

    if not isinstance(display_name, dict):
        display_name = {}

    lat, lng = normalize_coordinates(
        location.get("latitude"),
        location.get("longitude")
    )

    status_mapping = {
        "OPERATIONAL": "operational",
        "CLOSED_TEMPORARILY": "temporarily_closed",
        "CLOSED_PERMANENTLY": "permanently_closed"
    }

    raw_status = clean_string(raw.get("businessStatus"))

    status = status_mapping.get(
        raw_status,
        "unknown"
    )

    return {
        "provider": "google_maps",
        "source_place_id": clean_string(raw.get("id")),
        "source_name": clean_string(
            display_name.get("text")
        ),
        "source_address": clean_string(
            raw.get("formattedAddress")
        ),
        "source_latitude": lat,
        "source_longitude": lng,
        "source_phone": None,
        "source_category": clean_string(
            raw.get("primaryType")
        ),
        "source_business_status": status,
        "rating": None,
        "review_count": None,
        "source_url": clean_string(
            raw.get("googleMapsUri")
        ),
        "source_website_url": None,
        "collected_at": collected_at
    }

# 공공데이터 필드 표준화
def normalize_sbiz(
    raw: dict[str, Any],
    collected_at: str
) -> dict[str, Any]:

    lat, lng = normalize_coordinates(
        raw.get("위도"),
        raw.get("경도")
    )

    address = (
        clean_string(raw.get("도로명주소"))
        or clean_string(raw.get("지번주소"))
    )

    return {
        "provider": "sbiz_public_data",
        "source_place_id": clean_string(
            raw.get("상가업소번호")
        ),
        "source_name": clean_string(
            raw.get("상호명")
        ),
        "source_address": address,
        "source_road_address": clean_string(
            raw.get("도로명주소")
        ),
        "source_jibun_address": clean_string(
            raw.get("지번주소")
        ),
        "source_district": clean_string(
            raw.get("시군구명")
        ),
        "source_latitude": lat,
        "source_longitude": lng,
        "source_phone": None,
        "source_category": clean_string(
            raw.get("상권업종소분류명")
        ),
        "source_business_status": "unknown",
        "rating": None,
        "review_count": None,
        "source_url": (
            "https://www.data.go.kr/data/15083033/fileData.do"
        ),
        "source_website_url": None,
        "collected_at": collected_at
    }

# 서울시 인허가 데이터 필드 표준화
def normalize_license(
    raw: dict[str, Any],
    collected_at: str
) -> dict[str, Any]:

    agency_code = clean_string(
        raw.get("개방자치단체코드")
    )

    license_id = clean_string(
        raw.get("관리번호")
    )

    #자치단체 코드와 관리번호 결합
    source_place_id = (
        f"{agency_code}:{license_id}"
        if agency_code and license_id
        else None
    )

    road_address = clean_string(raw.get("도로명주소"))
    jibun_address = clean_string(raw.get("지번주소"))

    address = road_address or jibun_address

    district = None

    if address:
        parts = address.split()

        if len(parts) >= 2 and parts[1].endswith("구"):
            district = parts[1]

    return {
        "provider": "seoul_license",
        "source_place_id": source_place_id,
        "source_name": clean_string(raw.get("사업장명")),
        "source_address": address,
        "source_road_address": road_address,
        "source_jibun_address": jibun_address,
        "source_district": district,
        "source_latitude": None,
        "source_longitude": None,
        "source_phone": clean_string(raw.get("전화번호")),
        "source_category": clean_string(raw.get("업태구분명")),
        "source_business_status": "unknown",
        "source_license_status": clean_string(
            raw.get("영업상태명")
        ),
        "rating": None,
        "review_count": None,
        "source_url": (
            "https://data.seoul.go.kr/dataList/"
            "OA-23059/S/1/datasetView.do"
        ),
        "source_website_url": None,
        "collected_at": collected_at
    }

# 데이터 출처에 맞는 함수 선택 및 일괄 처리
def normalize_records(
    provider: str,
    records: list[dict[str, Any]],
    collected_at: str
) -> list[dict[str, Any]]:

    normalizers = {
        "kakao_map": normalize_kakao,
        "google_maps": normalize_google,
        "sbiz_public_data": normalize_sbiz,
        "seoul_license": normalize_license
    }

    if provider not in normalizers:
        raise ValueError(
            f"Unsupported provider: {provider}"
        )

    normalizer = normalizers[provider]

    return [
        normalizer(record, collected_at)
        for record in records
    ]