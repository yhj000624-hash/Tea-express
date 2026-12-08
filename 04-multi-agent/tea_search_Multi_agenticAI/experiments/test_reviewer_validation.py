
from reviewer_validation import validate_review_result


review_items = [
    {
        "place_name": "테스트 찻집",
        "criterion": "rest",
    },
    {
        "place_name": "테스트 찻집",
        "criterion": "tea_walk",
    },
]


def run_test(name, review_result, should_pass):
    errors = validate_review_result(review_items, review_result)

    passed = (len(errors) == 0) == should_pass

    print(f"[{'PASS' if passed else 'FAIL'}] {name}")

    if errors:
        for error in errors:
            print("  -", error)

    return passed


results = []

results.append(
    run_test(
        "Valid pass and fail",
        {
            "reviews": [
                {
                    "place_name": "테스트 찻집",
                    "criterion": "rest",
                    "review_status": "fail",
                    "review_reason": "좌석 공간에 대한 근거가 부족합니다.",
                },
                {
                    "place_name": "테스트 찻집",
                    "criterion": "tea_walk",
                    "review_status": "pass",
                    "review_reason": "근거 부족을 unknown으로 처리했습니다.",
                },
            ]
        },
        should_pass=True,
    )
)

results.append(
    run_test(
        "Valid uncertain",
        {
            "reviews": [
                {
                    "place_name": "테스트 찻집",
                    "criterion": "rest",
                    "review_status": "uncertain",
                    "review_reason": "추가 정보가 필요합니다.",
                },
                {
                    "place_name": "테스트 찻집",
                    "criterion": "tea_walk",
                    "review_status": "pass",
                    "review_reason": "적절한 unknown 판단입니다.",
                },
            ]
        },
        should_pass=True,
    )
)

results.append(
    run_test(
        "Invalid status",
        {
            "reviews": [
                {
                    "place_name": "테스트 찻집",
                    "criterion": "rest",
                    "review_status": "approved",
                    "review_reason": "잘못된 상태입니다.",
                },
                {
                    "place_name": "테스트 찻집",
                    "criterion": "tea_walk",
                    "review_status": "pass",
                    "review_reason": "정상입니다.",
                },
            ]
        },
        should_pass=False,
    )
)

results.append(
    run_test(
        "Missing criterion",
        {
            "reviews": [
                {
                    "place_name": "테스트 찻집",
                    "criterion": "rest",
                    "review_status": "pass",
                    "review_reason": "정상입니다.",
                },
            ]
        },
        should_pass=False,
    )
)

print()
if all(results):
    print("[ALL TESTS PASSED]")
else:
    print("[SOME TESTS FAILED]")
    raise SystemExit(1)
