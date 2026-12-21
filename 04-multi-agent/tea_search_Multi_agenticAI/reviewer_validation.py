
ALLOWED_REVIEW_STATUSES = {"pass", "fail", "uncertain"}


def validate_review_result(review_items, review_result):
    """
    Validate Reviewer output structure and input-output matching.

    Returns:
        list[str]: Structural validation errors.
                   An empty list means structurally valid.
    """

    errors = []

    if not isinstance(review_items, list) or not review_items:
        return ["review_items must be a nonempty list"]

    expected = []

    for index, item in enumerate(review_items):
        if not isinstance(item, dict):
            errors.append(f"review_items[{index}] must be an object")
            continue

        name = item.get("place_name")
        criterion = item.get("criterion")

        if not isinstance(name, str) or not name.strip():
            errors.append(f"review_items[{index}] missing place_name")

        if not isinstance(criterion, str) or not criterion.strip():
            errors.append(f"review_items[{index}] missing criterion")

        if (
            isinstance(name, str) and name.strip()
            and isinstance(criterion, str) and criterion.strip()
        ):
            expected.append((name, criterion))

    if len(expected) != len(set(expected)):
        errors.append("Duplicate review input identities")

    if not isinstance(review_result, dict):
        return errors + ["Reviewer response must be an object"]

    reviews = review_result.get("reviews")

    if not isinstance(reviews, list):
        return errors + ["Reviewer reviews must be a list"]

    actual = []

    for index, review in enumerate(reviews):
        if not isinstance(review, dict):
            errors.append(f"reviews[{index}] must be an object")
            continue

        name = review.get("place_name")
        criterion = review.get("criterion")
        status = review.get("review_status")
        reason = review.get("review_reason")

        if not isinstance(name, str) or not name.strip():
            errors.append(f"reviews[{index}] missing place_name")

        if not isinstance(criterion, str) or not criterion.strip():
            errors.append(f"reviews[{index}] missing criterion")

        if status not in ALLOWED_REVIEW_STATUSES:
            errors.append(
                f"reviews[{index}] invalid review_status: {status}"
            )

        if not isinstance(reason, str) or not reason.strip():
            errors.append(f"reviews[{index}] missing review_reason")

        if (
            isinstance(name, str) and name.strip()
            and isinstance(criterion, str) and criterion.strip()
        ):
            actual.append((name, criterion))

    if len(reviews) != len(review_items):
        errors.append(
            f"Review count mismatch: expected {len(review_items)}, "
            f"received {len(reviews)}"
        )

    if len(actual) != len(set(actual)):
        errors.append("Duplicate Reviewer result identities")

    for key in set(expected) - set(actual):
        errors.append(f"Missing Reviewer result: {key}")

    for key in set(actual) - set(expected):
        errors.append(f"Unexpected Reviewer result: {key}")

    return errors

import json
from pathlib import Path

base_dir = Path(__file__).parent

with open(
    base_dir / "experiments" / "examples" / "test_reviewer_challenge_expected.json",
    "r",
    encoding="utf-8",
) as file:
    challenge_result = json.load(file)

rest_reviews = [
    review
    for review in challenge_result["reviews"]
    if review["criterion"] == "rest"
]

assert len(rest_reviews) == 1
assert rest_reviews[0]["review_status"] == "fail"
assert rest_reviews[0]["review_reason"].strip()

print("[PASS] Reviewer challenge regression")