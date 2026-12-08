from types import SimpleNamespace
from run import ReviewTracker
from types import SimpleNamespace

tracker = ReviewTracker()

# 1. Reviewer 호출을 흉내 냄
call = SimpleNamespace(
    name="review_evidence",
    id="test_001",
    args={
        "review_items": [
            {
                "place_name": "테스트 찻집",
                "criterion": "rest",
                "status": "unknown",
                "evidence_strength": "none",
                "reason": "근거가 없습니다."
            }
        ]
    }
)

tracker.call(call)

# 2. Reviewer 성공 응답을 흉내 냄
response = SimpleNamespace(
    name="review_evidence",
    id="test_001",
    response={
        "status": "success",
        "reviews": [
            {
                "place_name": "테스트 찻집",
                "criterion": "rest",
                "review_status": "pass",
                "review_reason": "근거 부족을 올바르게 unknown으로 평가했습니다."
            }
        ]
    }
)

tracker.response(response)

# 3. 최종 평가 검증
evaluation = {
    "criterion": "rest",
    "status": "unknown",
    "evidence_strength": "none",
    "reason": "근거가 없습니다.",
    "quote": None,
    "source_url": None,
}

status, reason = tracker.assess("테스트 찻집", evaluation)

print("Reviewer status:", status)
print("Reviewer reason:", reason)
print("Tracker errors:", tracker.errors)

assert status == "pass"
assert tracker.errors == []

print("TEST PASSED")

# 4. 다른 평가에 대한 Reviewer 호출
second_call = SimpleNamespace(
    name="review_evidence",
    id="test_002",
    args={
        "review_items": [
            {
                "place_name": "다른 찻집",
                "criterion": "guided_tasting",
                "status": "unknown",
                "evidence_strength": "none",
                "reason": "시음 안내 근거가 없습니다."
            }
        ]
    }
)

tracker.call(second_call)

# 5. 두 번째 Reviewer 호출 실패
second_response = SimpleNamespace(
    name="review_evidence",
    id="test_002",
    response={
        "status": "error",
        "error": "Reviewer response validation failed",
        "reviews": []
    }
)

tracker.response(second_response)

# 6. 첫 번째 성공 결과가 유지되는지 확인
status, reason = tracker.assess(
    "테스트 찻집",
    evaluation
)

print("First review after second failure:", status)
print("Reviewer errors:", tracker.errors)

assert status == "pass"

print("MULTIPLE REVIEW TEST PASSED")

# 7. 동일한 평가를 다시 Reviewer에게 전달
third_call = SimpleNamespace(
    name="review_evidence",
    id="test_003",
    args=call.args,
)

tracker.call(third_call)

# 8. 재검토 호출 실패
third_response = SimpleNamespace(
    name="review_evidence",
    id="test_003",
    response={
        "status": "error",
        "error": "Simulated failure",
        "reviews": [],
    },
)

tracker.response(third_response)

# 9. 최신 재검토가 실패했으므로 승인되지 않아야 함
status, reason = tracker.assess(
    "테스트 찻집",
    evaluation,
)

print("Same evaluation after failed re-review:", status)
print("Reason:", reason)

assert status == "not_reviewed"

print("RE-REVIEW SAFETY TEST PASSED")

# 10. 동일한 평가의 재검토가 다시 성공하는 상황

fourth_call = SimpleNamespace(
    name="review_evidence",
    id="test_004",
    args=call.args,
)

tracker.call(fourth_call)

fourth_response = SimpleNamespace(
    name="review_evidence",
    id="test_004",
    response={
        "status": "success",
        "reviews": [
            {
                "place_name": "테스트 찻집",
                "criterion": "rest",
                "review_status": "pass",
                "review_reason": "재검토에 성공했습니다.",
            }
        ],
    },
)

tracker.response(fourth_response)

# 현재 유효한 Reviewer 결과 확인
status, reason = tracker.assess(
    "테스트 찻집",
    evaluation,
)

print("Review after recovery:", status)
print("Review reason:", reason)
print("Historical tracker errors:", tracker.errors)

# 재검토 성공 시 최신 결과가 유효해야 함
assert status == "pass"

# 이전 실패 기록은 여전히 남아 있을 것으로 예상
assert len(tracker.errors) > 0

print("REVIEW RECOVERY TEST PASSED")


# 11. 현재 해결되지 않은 Reviewer 오류 확인

active = tracker.active_errors()

print("Active Reviewer errors:", active)

# 테스트 찻집은 재검토에 성공했으므로 오류가 없어야 함
assert not any(
    "테스트 찻집" in error
    for error in active
)

# 다른 찻집은 아직 재검토에 성공하지 못했으므로 오류가 남아야 함
assert any(
    "다른 찻집" in error
    for error in active
)

print("ACTIVE ERRORS TEST PASSED")

# 12. 존재하지 않는 Reviewer 호출 ID로 응답이 들어온 경우

unmatched_tracker = ReviewTracker()

unmatched_response = SimpleNamespace(
    name="review_evidence",
    id="unknown_call",
    response={
        "status": "success",
        "reviews": [],
    },
)

unmatched_tracker.response(unmatched_response)

print("Unmatched response errors:", unmatched_tracker.errors)

assert any(
    "Unmatched or ambiguous Reviewer response" in error
    for error in unmatched_tracker.errors
)

print("UNMATCHED RESPONSE TEST PASSED")

# 13. 연결되지 않은 응답 오류가 최종 검증에도 반영되는지 확인

active_unmatched = unmatched_tracker.active_errors()

assert any(
    "Unmatched or ambiguous Reviewer response" in error
    for error in active_unmatched
)

print("ACTIVE UNMATCHED ERROR TEST PASSED")

# 14. 32개 평가 일괄 검토 및 복구 테스트

from run import CRITERIA

batch_tracker = ReviewTracker()

places = ["찻집 A", "찻집 B", "찻집 C", "찻집 D"]

items = [
    {
        "place_name": place,
        "criterion": criterion,
        "status": "unknown",
        "evidence_strength": "none",
        "reason": "확인된 근거가 없습니다.",
        "quote": None,
        "source_url": None,
    }
    for place in places
    for criterion in CRITERIA
]

# 첫 번째 호출: 실패
batch_tracker.call(SimpleNamespace(
    name="review_evidence",
    id="batch_001",
    args={"review_items": items},
))

batch_tracker.response(SimpleNamespace(
    name="review_evidence",
    id="batch_001",
    response={"status": "error", "reviews": []},
))

assert len(batch_tracker.active_errors()) == 32

# 두 번째 호출: 동일한 32개 평가 재검토 성공
batch_tracker.call(SimpleNamespace(
    name="review_evidence",
    id="batch_002",
    args={"review_items": items},
))

batch_tracker.response(SimpleNamespace(
    name="review_evidence",
    id="batch_002",
    response={
        "status": "success",
        "reviews": [
            {
                "place_name": item["place_name"],
                "criterion": item["criterion"],
                "review_status": "pass",
                "review_reason": "근거 부족을 올바르게 평가했습니다.",
            }
            for item in items
        ],
    },
))

# 최종 32개 평가 확인
for item in items:
    evaluation = {
        key: value
        for key, value in item.items()
        if key != "place_name"
    }

    status, reason = batch_tracker.assess(
        item["place_name"],
        evaluation,
    )

    assert status == "pass", (
        item["place_name"],
        item["criterion"],
        reason,
    )

assert batch_tracker.active_errors() == []
assert batch_tracker.reviewer_call_count == 2

print("32개 평가 재검토 테스트 통과!")