import copy

from run import process_result, ReviewTracker, CRITERIA
import validation
from types import SimpleNamespace


def make_candidate():
    evaluations = []

    for criterion in CRITERIA:
        evaluations.append({
            "criterion": criterion,
            "status": "unknown",
            "evidence_strength": "none",
            "reason": "확인 가능한 근거가 없습니다.",
            "quote": None,
            "source_url": None,
        })

    return {
        "name": "Test Tea House",
        "address": "123 Test Street, Seoul, South Korea",
        "evaluations": evaluations,
        "english_support": {
            "tea_learning": "unknown",
            "tea_experience": "unknown",
            "tea_expertise": "unknown",
            "guided_tasting": "unknown",
            "evidence": [],
        },
    }


def make_result():
    return {
        "candidates": [make_candidate()],
        "recommendations": [],
        "recommendation_summary": {
            "status": "no_match",
            "reason": "검증된 추천 장소가 없습니다.",
            "unmet_requirements": ["영어 지원 확인 불가"],
        },
    }


def make_validators():
    names = (
        "validate_criteria",
        "validate_evaluation_values",
        "validate_evidence",
        "validate_candidate_identity",
        "validate_english_support",
        "validate_source_verification",
    )

    return {
        name: getattr(validation, name)
        for name in names
    }


def fake_verifier(source_url, quote):
    return {"source_verification_status": "verified"}


def run_test(tracker, raw, verifier=fake_verifier):
    return process_result(
        raw,
        tracker,
        make_validators(),
        verifier,
    )


def test_reviewer_failure():
    tracker = ReviewTracker()
    result = run_test(tracker, make_result())

    candidate = result["validation"]["candidates"][0]

    assert candidate["reviewer_passed"] is False
    assert candidate["fully_verified"] is False

    print("Reviewer 미검토 차단 테스트 통과!")


def test_source_failure():
    tracker = ReviewTracker()
    raw = make_result()

    evaluation = raw["candidates"][0]["evaluations"][0]

    evaluation.update({
        "status": "supported",
        "evidence_strength": "strong",
        "quote": "English tea workshop available",
        "source_url": "https://example.com/tea",
    })

    def failed_verifier(source_url, quote):
        return {"source_verification_status": "mismatch"}

    result = run_test(tracker, raw, failed_verifier)

    candidate = result["validation"]["candidates"][0]

    assert candidate["source_passed"] is False
    assert candidate["fully_verified"] is False

    print("출처 검증 실패 차단 테스트 통과!")


def test_full_verification_success():
    tracker = ReviewTracker()
    raw = make_result()

    candidate = raw["candidates"][0]
    name = candidate["name"]

    # 1. 모든 평가를 Reviewer에게 전달
    review_items = []

    for evaluation in candidate["evaluations"]:
        review_items.append({
            "place_name": name,
            **copy.deepcopy(evaluation),
        })

    tracker.call(SimpleNamespace(
        name="review_evidence",
        id="integration_001",
        args={"review_items": review_items},
    ))

    # 2. Reviewer가 모든 평가를 승인
    tracker.response(SimpleNamespace(
        name="review_evidence",
        id="integration_001",
        response={
            "status": "success",
            "reviews": [
                {
                    "place_name": item["place_name"],
                    "criterion": item["criterion"],
                    "review_status": "pass",
                    "review_reason": "평가 상태가 적절합니다.",
                }
                for item in review_items
            ],
        },
    ))

    # 3. 전체 검증 실행
    result = run_test(tracker, raw)

    candidate_result = result["validation"]["candidates"][0]

    # 4. 세 가지 검증 모두 통과해야 함
    assert candidate_result["structure_passed"] is True, (
        candidate_result["structure_errors"]
    )

    assert candidate_result["source_passed"] is True, (
        candidate_result["source_errors"]
    )

    assert candidate_result["reviewer_passed"] is True, (
        candidate_result["reviewer_errors"]
    )

    assert candidate_result["fully_verified"] is True

    # 5. 해결되지 않은 Reviewer 오류가 없어야 함
    assert result["validation"]["reviewer_tool_errors"] == []

    # 6. 전체 결과의 형식 오류도 없어야 함
    assert result["validation"]["global_errors"] == []
    assert result["validation"]["recommendation_errors"] == []

    print("전체 검증 정상 통과 테스트 성공!")

if __name__ == "__main__":
    test_reviewer_failure()
    test_source_failure()
    test_full_verification_success()

    print("통합 테스트 전체 통과!")
