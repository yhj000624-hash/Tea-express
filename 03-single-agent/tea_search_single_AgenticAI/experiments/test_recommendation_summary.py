
import copy
import json
from pathlib import Path

from run import process_result, ReviewTracker


# 기존에 저장한 Agent 결과 사용 (API 호출 없음)
path = Path("results/raw_20261011_072802_154287.json")

with open(path, "r", encoding="utf-8") as f:
    original = json.load(f)


# run.py에서 사용 중인 실제 검증 함수 불러오기
import validation

validators = {
    name: getattr(validation, name)
    for name in (
        "validate_criteria",
        "validate_evaluation_values",
        "validate_evidence",
        "validate_candidate_identity",
        "validate_english_support",
        "validate_source_verification",
    )
}


# 기존 후보 검증과 분리해서 추천 요약만 테스트
# 출처 검증에는 실제 웹/API를 호출하지 않음
def fake_verifier(source_url, quote):
    return {}


def check_summary(raw):
    tracker = ReviewTracker()
    result = process_result(
        raw, tracker, validators, fake_verifier
    )
    return result["validation"]["recommendation_errors"]


# TEST 1: 추천이 없고 이유가 있는 경우
test1 = copy.deepcopy(original)
test1["recommendation_summary"] = {
    "status": "no_match",
    "reason": "영어 지원이 확인된 장소가 없습니다.",
    "unmet_requirements": ["영어 안내 지원"],
}

errors1 = check_summary(test1)
print("TEST 1:", "PASS" if not errors1 else "FAIL", errors1)


# TEST 2: 추천이 없는데 이유도 없는 경우
test2 = copy.deepcopy(original)
test2["recommendation_summary"] = {
    "status": "no_match",
    "reason": "",
    "unmet_requirements": [],
}

errors2 = check_summary(test2)
print("TEST 2:", "PASS" if errors2 else "FAIL", errors2)


# TEST 3: 추천이 없는데 recommended라고 표시한 경우
test3 = copy.deepcopy(original)
test3["recommendation_summary"] = {
    "status": "recommended",
    "reason": "추천할 장소가 있습니다.",
    "unmet_requirements": [],
}

errors3 = check_summary(test3)
print("TEST 3:", "PASS" if errors3 else "FAIL", errors3)


# TEST 4: recommendation_summary 자체가 없는 경우
test4 = copy.deepcopy(original)
test4.pop("recommendation_summary", None)

errors4 = check_summary(test4)
print("TEST 4:", "PASS" if errors4 else "FAIL", errors4)
