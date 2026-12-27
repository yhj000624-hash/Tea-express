import re
import unicodedata

from difflib import SequenceMatcher
from math import (
    radians,
    sin,
    cos,
    sqrt,
    asin
)
from typing import Any


WEIGHTS = {
    "name": 0.35,
    "address": 0.30,
    "phone": 0.20,
    "coordinates": 0.15
}

MATCH_THRESHOLD = 0.90
MIN_COVERAGE = 0.70
MIN_NAME_SIMILARITY = 0.80
MAX_DISTANCE_METERS = 100


# ----------------------------------------
# Text normalization
# ----------------------------------------

def normalize_text(value: str | None) -> str:

    if not value:
        return ""

    value = unicodedata.normalize("NFKC", value)
    value = value.casefold()

    return re.sub(r"[\W_]+", "", value)


def text_similarity(
    first: str | None,
    second: str | None
) -> float | None:

    first = normalize_text(first)
    second = normalize_text(second)

    if not first or not second:
        return None

    return SequenceMatcher(
        None,
        first,
        second
    ).ratio()


# ----------------------------------------
# Phone comparison
# ----------------------------------------

def normalize_phone(value: str | None) -> str:

    if not value:
        return ""

    phone = re.sub(r"\D", "", value)

    if phone.startswith("82"):
        phone = "0" + phone[2:]

    return phone


def phone_similarity(
    first: str | None,
    second: str | None
) -> float | None:

    first = normalize_phone(first)
    second = normalize_phone(second)

    if not first or not second:
        return None

    return 1.0 if first == second else 0.0


# ----------------------------------------
# Geographic distance
# ----------------------------------------

def haversine_distance(
    lat1: float,
    lng1: float,
    lat2: float,
    lng2: float
) -> float:

    earth_radius = 6_371_000

    lat1, lng1, lat2, lng2 = map(
        radians,
        [lat1, lng1, lat2, lng2]
    )

    delta_lat = lat2 - lat1
    delta_lng = lng2 - lng1

    a = (
        sin(delta_lat / 2) ** 2
        + cos(lat1)
        * cos(lat2)
        * sin(delta_lng / 2) ** 2
    )

    a = min(1.0, max(0.0, a))

    return 2 * earth_radius * asin(sqrt(a))


def coordinate_similarity(
    first: dict[str, Any],
    second: dict[str, Any]
) -> float | None:

    coordinates = [
        first.get("source_latitude"),
        first.get("source_longitude"),
        second.get("source_latitude"),
        second.get("source_longitude")
    ]

    if any(value is None for value in coordinates):
        return None

    distance = haversine_distance(*coordinates)

    return max(
        0.0,
        1.0 - distance / MAX_DISTANCE_METERS
    )


# ----------------------------------------
# Weighted matching
# ----------------------------------------

def compare_records(
    first: dict[str, Any],
    second: dict[str, Any]
) -> dict[str, Any]:

    similarities = {
        "name": text_similarity(
            first.get("source_name"),
            second.get("source_name")
        ),
        "address": text_similarity(
            first.get("source_address"),
            second.get("source_address")
        ),
        "phone": phone_similarity(
            first.get("source_phone"),
            second.get("source_phone")
        ),
        "coordinates": coordinate_similarity(
            first,
            second
        )
    }

    available = {
        key: value
        for key, value in similarities.items()
        if value is not None
    }

    coverage = sum(
        WEIGHTS[key]
        for key in available
    )

    weighted_sum = sum(
        WEIGHTS[key] * value
        for key, value in available.items()
    )

    score = (
        weighted_sum / coverage
        if coverage > 0
        else 0.0
    )

    # Strong conflicting evidence
    conflicts = []

    if similarities["phone"] == 0.0:
        conflicts.append("phone_mismatch")

    if similarities["coordinates"] == 0.0:
        conflicts.append("coordinate_mismatch")

    name_score = similarities["name"] or 0.0

    additional_evidence = (
        (similarities["address"] or 0.0) >= 0.90
        or similarities["phone"] == 1.0
        or (similarities["coordinates"] or 0.0) >= 0.80
    )

    is_match = (
        score >= MATCH_THRESHOLD
        and coverage >= MIN_COVERAGE
        and name_score >= MIN_NAME_SIMILARITY
        and additional_evidence
        and not conflicts
    )

    return {
        "score": round(score, 4),
        "coverage": round(coverage, 4),
        "similarities": similarities,
        "conflicts": conflicts,
        "is_match": is_match
    }