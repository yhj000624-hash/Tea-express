from tools import collected_sources, verify_source_quote
from validation import validate_source_verification

# 테스트용 가짜 원문
collected_sources.clear()

url = "https://example.com/tea"

collected_sources[url] = [
    {
        "source_type": "page_content",
        "content": "한국차에 대한 영어 설명을 제공합니다.",
    }
]

# 1. 원문에 존재하는 인용문
verified = verify_source_quote(
    url,
    "한국차에 대한 영어 설명을 제공합니다.",
)

# 2. 원문에 존재하지 않는 인용문
mismatch = verify_source_quote(
    url,
    "매일 영어 다도 클래스를 운영합니다.",
)

# 3. 수집하지 않은 출처
not_checked = verify_source_quote(
    "https://example.com/other",
    "영어 설명을 제공합니다.",
)

assert verified["source_verification_status"] == "verified"
assert mismatch["source_verification_status"] == "mismatch"
assert not_checked["source_verification_status"] == "not_checked"

# 4. 원문 검증 실패를 validation.py가 잡아내는지 확인
candidate = {
    "name": "테스트 찻집",
    "evaluations": [
        {
            "criterion": "korean_tea_learning",
            "status": "supported",
            "quote": "매일 영어 다도 클래스를 운영합니다.",
            "source_url": url,
            **mismatch,
        }
    ],
    "english_support": {"evidence": []},
}

errors = validate_source_verification(candidate)

assert errors, "원문 불일치가 검증 오류로 기록되어야 합니다."

print("PASS: 원문 일치")
print("PASS: 원문 불일치")
print("PASS: 미수집 출처")
print("PASS: 검증 실패 감지")
print("ALL TESTS PASSED!")