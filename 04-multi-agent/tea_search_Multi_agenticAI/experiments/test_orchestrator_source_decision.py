import pytest
from orchestrator_decision import decide_candidate


def make_candidate(source_status, evaluation_status="supported"):
    return {
        "name": "테스트 찻집",
        "address": "테스트 주소",
        "evaluations": [
            {
                "criterion": "rest",
                "status": evaluation_status,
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


def run_case(
    name,
    review_status,
    source_status,
    expected_effective,
    expected_candidate,
    # required_criteria를 고정하지 않고, run_case()를 호출할 때마다 다르게 전달하려면
    required_criteria, 
    evaluation_status="supported"
):
    result = decide_candidate(
        make_candidate(source_status, evaluation_status),
        make_reviews(review_status),
        #외부에서 전달받은 required_criteria를 그대로 decide_candidate()에 전달하려면
        required_criteria=required_criteria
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
    run_case(
        "Reviewer pass + verified source",
        "pass",
        "verified",
        "supported",
        "eligible",
        required_criteria={"rest"},
    )

    # Test 2: Reviewer는 통과했지만 원문 불일치
    run_case(
        "Reviewer pass + mismatched source",
        "pass",
        "mismatch",
        "unknown",
        "unresolved",
        required_criteria={"rest"},
    )

    # Test 3: 원문은 확인됐지만 Reviewer가 거부
    run_case(
        "Reviewer fail + verified source",
        "fail",
        "verified",
        "unknown",
        "excluded",
        required_criteria={"rest"},
    )

    # Test 4: Reviewer와 원문 모두 미확인
    run_case(
        "Reviewer uncertain + unchecked source",
        "uncertain",
        "not_checked",
        "unknown",
        "unresolved",
        required_criteria={"rest"},
    )

    #Test 5: Reviewer pass + mismatched source + 필수 조건 없음
    run_case(
        "Reviewer pass + mismatched source",
        "pass",
        "mismatch",
        "unknown",
        "unresolved",
        required_criteria=set(),  # 필수 조건 없음
    )

   # Test 6: All unknown + 필수 조건 없음
    run_case(
        "All unknown without mismatch",
        "pass",
        "verified",
        "unknown",
        "unresolved",
        required_criteria=set(),
        evaluation_status="unknown",
    )
    print("\n[ALL SOURCE + REVIEWER DECISION TESTS PASSED]")

def test_source_decisions():
    main()


if __name__ == "__main__":
    main()
