from typing import Any

from data_pipeline.preprocessing.deduplicator import (
    compare_records
)

# Provider와 매장 ID를 조합해 고유 식별
def source_key(record: dict[str, Any]) -> tuple:

    return (
        record["provider"],
        record["source_place_id"]
    )

# ----------------------------------------
# Remove repeated source records 같은 API에서 반복 수집된 동일 ID제거
# ----------------------------------------

def remove_source_duplicates(
    records: list[dict[str, Any]]
) -> list[dict[str, Any]]:

    unique_records = {}

    for record in records:

        key = source_key(record)
        unique_records[key] = record

    return list(unique_records.values())

# ----------------------------------------
# Group matching records / 동일 매장끼리 그룹화
# ----------------------------------------

def group_records(
    records: list[dict[str, Any]]
) -> list[list[dict[str, Any]]]:

    records = remove_source_duplicates(records)

    groups = []

    for record in records:

        matching_groups = []

        for group in groups:

            # Do not automatically merge different
            # IDs from the same provider.
            if any(
                member["provider"] == record["provider"]
                for member in group
            ):
                continue

            comparisons = [
                compare_records(record, member)
                for member in group
            ]

            if all(
                result["is_match"]
                for result in comparisons
            ):
                matching_groups.append(group)

        # Merge only when exactly one group matches.
        if len(matching_groups) == 1:

            matching_groups[0].append(record)

        else:

            groups.append([record])

    return groups

# ----------------------------------------
# Field-level fusion / 결측값이 아닌 첫 번째 값 선택
# ----------------------------------------

def first_available(
    records: list[dict[str, Any]],
    field: str
) -> Any:

    for record in records:

        value = record.get(field)

        if value is not None and value != "":
            return value

    return None

# 영업 상태 통합 및 충돌 처리
def resolve_business_status(
    records: list[dict[str, Any]]
) -> str:

    known_statuses = {
        record["source_business_status"]
        for record in records
        if record.get("source_business_status")
        not in (None, "unknown")
    }

    if len(known_statuses) == 1:
        return next(iter(known_statuses))

    return "unknown"

# 하나의 매장 그룹을 통한 레코드로 변환
def fuse_group(
    group: list[dict[str, Any]]
) -> dict[str, Any]:

    if not group:
        raise ValueError("Cannot fuse an empty group.")

    # Prefer Kakao for Korean names and addresses.
    ordered = sorted(
        group,
        key=lambda record: (
            record["provider"] != "kakao_map"
        )
    )

    latitude = None
    longitude = None

    # Keep latitude and longitude from the same source.
    for record in ordered:

        lat = record.get("source_latitude")
        lng = record.get("source_longitude")

        if lat is not None and lng is not None:

            latitude = lat
            longitude = lng
            break

    return {
        "name": first_available(
            ordered, "source_name"
        ),
        "address": first_available(
        ordered, "source_address"
        ),
        "road_address": first_available(
            ordered, "source_road_address"
        ),
        "jibun_address": first_available(
            ordered, "source_jibun_address"
        ),
        "district": first_available(
            ordered, "source_district"
        ),
        "latitude": latitude,
        "longitude": longitude,
        "phone": first_available(
            ordered, "source_phone"
        ),
        "business_status": resolve_business_status(
            ordered
        ),
        "source_count": len(group),
        "sources": group
    }

# ----------------------------------------
# Batch fusion 전체 데이터 일괄 통합
# ----------------------------------------

def fuse_records(
    records: list[dict[str, Any]]
) -> list[dict[str, Any]]:

    groups = group_records(records)

    return [
        fuse_group(group)
        for group in groups
    ]