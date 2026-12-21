from dataclasses import dataclass, field
from personalized_ranking import CRITERIA


@dataclass
class SearchIntent:
    location: str | None = None
    activities: list[str] = field(default_factory=list)
    atmosphere: list[str] = field(default_factory=list)
    companions: list[str] = field(default_factory=list)
    preferences: list[str] = field(default_factory=list)
    preferred_criteria: list[str] = field(default_factory=list)
    def to_dict(self) -> dict:
        return {
            "location": self.location,
            "activities": self.activities,
            "atmosphere": self.atmosphere,
            "companions": self.companions,
            "preferences": self.preferences,
            "preferred_criteria": self.preferred_criteria,
        }


def validate_search_intent(intent: dict) -> list[str]:
    if not isinstance(intent, dict):
        return ["Intent must be a dictionary"]

    errors = []

    required_fields = [
        "location",
        "activities",
        "atmosphere",
        "companions",
        "preferences",
        "preferred_criteria",
    ]

    for field_name in required_fields:
        if field_name not in intent:
            errors.append(f"Missing field: {field_name}")

    if errors:
        return errors

    location = intent["location"]

    if location is not None:
        if not isinstance(location, str):
            errors.append("location must be a string or None")
        elif not location.strip():
            errors.append("location cannot be empty")

    for field_name in required_fields[1:]:
        value = intent[field_name]

        if not isinstance(value, list):
            errors.append(f"{field_name} must be a list")
            continue

        if not all(
            isinstance(item, str) and item.strip()
            for item in value
        ):
            errors.append(
                f"{field_name} must contain non-empty strings"
            )
            continue

        normalized = [
            item.strip().casefold()
            for item in value
        ]

        if len(normalized) != len(set(normalized)):
            errors.append(
                f"{field_name} contains duplicate values"
            )

    if not errors:
        unknown_criteria = (
            set(intent["preferred_criteria"]) - set(CRITERIA)
        )

        if unknown_criteria:
            errors.append(
                f"Unknown ranking criteria: {sorted(unknown_criteria)}"
            )

    return errors
    return errors