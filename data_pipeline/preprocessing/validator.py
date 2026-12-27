from datetime import datetime, timedelta
from typing import Any

from data_pipeline.preprocessing.normalizer import (
    clean_string,
    normalize_coordinates
)

VALID_PROVIDERS = {
    "kakao_map",
    "google_maps",
    "sbiz_public_data",
    "seoul_license"
}

VALID_BUSINESS_STATUSES = {
    "operational",
    "temporarily_closed",
    "permanently_closed",
    "unknown"
}

def validate_record(
    record: dict[str, Any]
) -> list[str]:
    """Return validation errors for a normalized record."""

    errors = []

    # 1. Provider validation
    if record.get("provider") not in VALID_PROVIDERS:
        errors.append("invalid_provider")

    # 2. Required fields
    required_fields = [
        "source_place_id",
        "source_name"
    ]

    for field in required_fields:

        if not clean_string(record.get(field)):
            errors.append(f"missing_{field}")

    # 3. Location validation
    address = clean_string(
        record.get("source_address")
    )

    raw_lat = record.get("source_latitude")
    raw_lng = record.get("source_longitude")

    lat, lng = normalize_coordinates(
        raw_lat,
        raw_lng
    )

    if raw_lat is not None or raw_lng is not None:

        if lat is None or lng is None:
            errors.append("invalid_coordinates")

    if address is None and (lat is None or lng is None):
        errors.append("missing_location")

    # 4. Business status validation
    if (
        record.get("source_business_status")
        not in VALID_BUSINESS_STATUSES
    ):
        errors.append("invalid_business_status")

    # 5. Collection timestamp validation
    collected_at = record.get("collected_at")

    try:
        timestamp = datetime.fromisoformat(collected_at)

        if timestamp.utcoffset() != timedelta(0):
            errors.append("invalid_timestamp_timezone")

    except (TypeError, ValueError):
        errors.append("invalid_timestamp")

    return errors

def validate_records(
    records: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Separate valid and invalid records."""

    valid_records = []
    invalid_records = []

    for record in records:

        errors = validate_record(record)

        if errors:
            invalid_records.append({
                "record": record,
                "errors": errors
            })

        else:
            valid_records.append(record)

    return valid_records, invalid_records