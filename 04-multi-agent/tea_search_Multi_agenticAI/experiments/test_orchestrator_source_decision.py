
from orchestrator_decision import decide_candidate


def make_candidate(source_status):
    return {
        "name": "테스트 찻집",
        "address": "테스트 주소",
        "evaluations": [
            {
                "criterion": "rest",
                "status": "supported",
                "evidence_strength": "moderate",
                "reason": "조용한 좌석이 있다고 설명합니다.",
                "quote": "조용한 좌석에서 전통차를 마실 수 있습니다.",
                "source_url": "https://example.com/test-tea-house",
                "source_verification_status": source_status,
            }
        ],
    }


def make_reviews(review_status):
    return [
        {
            "place_name": "테스트 찻집",
            "criterion": "rest",
            "review_status": review_status,
            "review_reason": "테스트용 판단",
        }
    ]


def test_case(
    name,
    review_status,
    source_status,
    expected_effective,
    expected_candidate,
):
    result = decide_candidate(
        make_candidate(source_status),
        make_reviews(review_status),
        required_criteria={"rest"},
    )

    evaluation = result["evaluations"][0]

    actual_effective = evaluation["effective_status"]
    actual_candidate = result["recommendation_status"]

    assert actual_effective == expected_effective, (
        f"{name}: expected effective_status="
        f"{expected_effective}, got {actual_effective}"
    )

    assert actual_candidate == expected_candidate, (
        f"{name}: expected recommendation_status="
        f"{expected_candidate}, got {actual_candidate}"
    )

    print(f"[PASS] {name}")
    print(f"  effective_status: {actual_effective}")
    print(f"  recommendation_status: {actual_candidate}")


def main():
    # Test 1: Reviewer와 Source Verification 모두 통과
    test_case(
        "Reviewer pass + verified source",
        "pass",
        "verified",
        "supported",
        "eligible",
    )

    # Test 2: Reviewer는 통과했지만 원문 불일치
    test_case(
        "Reviewer pass + mismatched source",
        "pass",
        "mismatch",
        "unknown",
        "unresolved",
    )

    # Test 3: 원문은 확인됐지만 Reviewer가 거부
    test_case(
        "Reviewer fail + verified source",
        "fail",
        "verified",
        "unknown",
        "excluded",
    )

    # Test 4: Reviewer와 원문 모두 미확인
    test_case(
        "Reviewer uncertain + unchecked source",
        "uncertain",
        "not_checked",
        "unknown",
        "unresolved",
    )

    print("\n[ALL SOURCE + REVIEWER DECISION TESTS PASSED]")


if __name__ == "__main__":
    main()
