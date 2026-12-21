
import copy
import json
from pathlib import Path

from orchestrator_validation import validate_pipeline_results


BASE_DIR = Path(__file__).parent / "examples"


def load_json(filename):
    return json.loads(
        (BASE_DIR / filename).read_text(encoding="utf-8")
    )


def build_search_fixture(evaluation_result):
    """평가 결과의 후보 정보로 Search 테스트 데이터를 구성합니다."""
    return {
        "candidates": [
            {
                "name": candidate["name"],
                "address": candidate["address"],
                "evidence": [],
                "unresolved_questions": [],
            }
            for candidate in evaluation_result["candidates"]
        ]
    }


def run_test(name, search_result, evaluation_result, review_result, expected_valid):
    errors = validate_pipeline_results(
        search_result,
        evaluation_result,
        review_result,
    )

    actual_valid = len(errors) == 0

    if actual_valid != expected_valid:
        print(f"[FAIL] {name}")
        for error in errors:
            print(" -", error)
        raise AssertionError(
            f"Expected valid={expected_valid}, got {actual_valid}"
        )

    print(f"[PASS] {name}")

    if errors:
        for error in errors:
            print(" -", error)


def main():
    evaluation_result = load_json(
        "test_reviewer_challenge_input.json"
    )

    review_result = load_json(
        "test_reviewer_challenge_expected.json"
    )

    search_result = build_search_fixture(evaluation_result)

    # Test 1: 모든 Agent 결과의 구조 및 연결 관계가 올바름
    # Reviewer의 fail은 정상적인 판단 결과이므로
    # 구조 검증 자체는 통과해야 합니다.
    run_test(
        "Valid pipeline structure",
        search_result,
        evaluation_result,
        review_result,
        expected_valid=True,
    )

    # Test 2: Evaluation Agent가 후보 이름을 바꾼 경우
    mismatched_evaluation = copy.deepcopy(evaluation_result)
    mismatched_evaluation["candidates"][0]["name"] = "다른 찻집"

    run_test(
        "Candidate identity mismatch",
        search_result,
        mismatched_evaluation,
        review_result,
        expected_valid=False,
    )

    # Test 3: Evaluation Agent가 Criterion 하나를 누락한 경우
    missing_criterion = copy.deepcopy(evaluation_result)
    missing_criterion["candidates"][0]["evaluations"].pop()

    run_test(
        "Missing evaluation criterion",
        search_result,
        missing_criterion,
        review_result,
        expected_valid=False,
    )

    # Test 4: Reviewer가 잘못된 status를 반환한 경우
    invalid_review = copy.deepcopy(review_result)
    invalid_review["reviews"][0]["review_status"] = "approved"

    run_test(
        "Invalid Reviewer status",
        search_result,
        evaluation_result,
        invalid_review,
        expected_valid=False,
    )

    print("\n[ALL ORCHESTRATOR VALIDATION TESTS PASSED]")


if __name__ == "__main__":
    main()
