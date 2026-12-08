
import json
from pathlib import Path

from orchestrator_decision import decide_candidate


BASE_DIR = Path(__file__).parent


def load_json(filename):
    return json.loads(
        (BASE_DIR / filename).read_text(encoding="utf-8")
    )


def main():
    evaluation_result = load_json(
        "test_reviewer_challenge_input.json"
    )
    review_result = load_json(
        "test_reviewer_challenge_expected.json"
    )

    candidate = evaluation_result["candidates"][0]
    reviews = review_result["reviews"]

    # Test 1: rest가 필수 조건이 아닌 경우
    result = decide_candidate(
        candidate,
        reviews,
        required_criteria=set(),
    )

    rest = next(
        item for item in result["evaluations"]
        if item["criterion"] == "rest"
    )

    assert rest["review_status"] == "fail"
    assert rest["effective_status"] == "unknown"
    assert result["recommendation_status"] == "unresolved"

    print("[PASS] Reviewer fail prevents unsupported claim")
    print("[STATUS]", result["recommendation_status"])

    # Test 2: rest가 필수 조건인 경우
    required_result = decide_candidate(
        candidate,
        reviews,
        required_criteria={"rest"},
    )

    assert required_result["recommendation_status"] == "excluded"

    print("[PASS] Required criterion failure excludes candidate")
    print("[STATUS]", required_result["recommendation_status"])

    print("\n[ALL DECISION TESTS PASSED]")


if __name__ == "__main__":
    main()
