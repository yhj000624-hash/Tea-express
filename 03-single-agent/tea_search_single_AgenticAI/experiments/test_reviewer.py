from reviewer import validate_review_result


# 원래 검토해야 하는 항목
review_items = [
    {
        "place_name": "테스트 찻집",
        "criterion": "tea_walk"
    },
    {
        "place_name": "테스트 찻집",
        "criterion": "rest"
    }
]


# 테스트 1: 정상 응답
valid_result = {
    "reviews": [
        {
            "place_name": "테스트 찻집",
            "criterion": "tea_walk",
            "review_status": "pass",
            "review_reason": "근거가 기준을 뒷받침함"
        },
        {
            "place_name": "테스트 찻집",
            "criterion": "rest",
            "review_status": "uncertain",
            "review_reason": "근거가 부족함"
        }
    ]
}


# 테스트 2: 항목 누락
invalid_result = {
    "reviews": [
        {
            "place_name": "테스트 찻집",
            "criterion": "tea_walk",
            "review_status": "pass",
            "review_reason": "근거가 기준을 뒷받침함"
        }
    ]
}


print("=== TEST 1: 정상 응답 ===")
errors = validate_review_result(review_items, valid_result)
print("PASS" if not errors else errors)

print("\n=== TEST 2: 항목 누락 ===")
errors = validate_review_result(review_items, invalid_result)
print("PASS: 오류를 정상적으로 감지함" if errors else "FAIL")
for error in errors:
    print("-", error)



# 테스트 3: 중복된 평가 항목
duplicate_result = {
    "reviews": [
        valid_result["reviews"][0],
        valid_result["reviews"][0]
    ]
}

# 테스트 4: 잘못된 검토 상태
wrong_status_result = {
    "reviews": [
        {
            **valid_result["reviews"][0],
            "review_status": "approved"
        },
        valid_result["reviews"][1]
    ]
}

# 테스트 5: 검토 이유 누락
missing_reason_result = {
    "reviews": [
        {
            **valid_result["reviews"][0],
            "review_reason": ""
        },
        valid_result["reviews"][1]
    ]
}

test_cases = [
    ("중복 항목", duplicate_result),
    ("잘못된 상태", wrong_status_result),
    ("검토 이유 누락", missing_reason_result)
]

for test_name, test_result in test_cases:
    errors = validate_review_result(review_items, test_result)

    print(f"\n=== {test_name} 테스트 ===")

    if errors:
        print("PASS: 오류 감지 성공")
        for error in errors:
            print("-", error)
    else:
        print("FAIL: 오류를 감지하지 못함")
