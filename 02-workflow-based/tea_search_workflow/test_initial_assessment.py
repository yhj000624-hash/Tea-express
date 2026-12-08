from copy import deepcopy

from .ranking import (
    FIT_CRITERIA,
    assign_candidate_ids,
    merge_initial_assessments,
    select_top_candidates,
)


def main():
    # 이름이 같아도 주소가 다르면 서로 다른 후보
    candidates = assign_candidate_ids([
        {
            "name": "연습찻집",
            "address": "서울 종로구 연습길 1",
            "evidence": [
                {
                    "field": "휴식",
                    "quote": "편안하게 쉬어갈 수 있는 차 공간입니다.",
                    "source_url": "https://example.com/a",
                }
            ],
        },
        {
            "name": "연습찻집",
            "address": "서울 종로구 연습길 2",
            "evidence": [
                {
                    "field": "차 판매",
                    "quote": "차를 판매합니다.",
                    "source_url": "https://example.com/b",
                }
            ],
        },
    ])

    assert candidates[0]["candidate_id"] != candidates[1]["candidate_id"]

    # 모든 후보에 동일한 8개 평가 항목 생성
    evaluation = {"candidates": []}

    for candidate in candidates:
        evaluation["candidates"].append({
            "candidate_id": candidate["candidate_id"],
            "assessments": [
                {
                    "segment": segment,
                    "criterion": criterion,
                    "status": "unknown",
                    "evidence_strength": "none",
                    "reason": "관련 근거가 없습니다.",
                    "evidence": None,
                    "source_url": None,
                }
                for segment, criteria in FIT_CRITERIA.items()
                for criterion in criteria
            ],
        })

    # 첫 후보의 휴식 항목에만 근거가 있다고 가정
    for assessment in evaluation["candidates"][0]["assessments"]:
        if assessment["criterion"] == "rest":
            assessment.update({
                "status": "supported",
                "evidence_strength": "strong",
                "reason": "편안하게 쉬어갈 수 있는 공간이라고 직접 설명합니다.",
                "evidence": "편안하게 쉬어갈 수 있는 차 공간입니다.",
                "source_url": "https://example.com/a",
            })

    # 평가 순서를 뒤집어도 이름·순서가 아닌 ID로 연결되어야 함
    evaluation["candidates"].reverse()

    merged = merge_initial_assessments(
        candidates,
        evaluation,
    )

    assert merged[0]["fit"] == {
        "supported": 1,
        "contradicted": 0,
        "unknown": 7,
    }

    assert merged[1]["fit"] == {
        "supported": 0,
        "contradicted": 0,
        "unknown": 8,
    }

    print("통과: 같은 이름의 후보도 ID로 정확히 연결됩니다.")

    # --------------------------------------------------
    # 잘못된 평가를 거절하는지 확인
    # --------------------------------------------------

    def expect_rejection(data, label):
        try:
            merge_initial_assessments(candidates, data)
        except ValueError:
            print("통과:", label)
        else:
            raise AssertionError(
                f"잘못된 평가를 허용했습니다: {label}"
            )

    # 1. 평가 항목 누락
    missing = deepcopy(evaluation)

    missing["candidates"][0]["assessments"].pop()

    expect_rejection(
        missing,
        "평가 항목 누락 차단",
    )

    # 2. 후보 평가 중복
    duplicate = deepcopy(evaluation)

    duplicate["candidates"].append(
        deepcopy(duplicate["candidates"][0])
    )

    expect_rejection(
        duplicate,
        "후보 평가 중복 차단",
    )

    # 3. 후보 evidence에 없는 인용 사용
    invented = deepcopy(evaluation)

    invented["candidates"][0]["assessments"][0].update({
        "status": "supported",
        "evidence_strength": "strong",
        "reason": "직접 근거라고 잘못 가정합니다.",
        "evidence": "원래 자료에 없는 문구",
        "source_url": "https://example.com/b",
    })

    expect_rejection(
        invented,
        "근거에 없는 인용 차단",
    )

    # --------------------------------------------------
    # evidence_strength 규칙 검사
    # --------------------------------------------------

    # 4. supported / weak 차단
    invalid_supported_weak = deepcopy(evaluation)

    target = invalid_supported_weak["candidates"][0]["assessments"][0]

    target.update({
        "status": "supported",
        "evidence_strength": "weak",
        "reason": "약한 근거인데 supported로 잘못 판단",
        "evidence": "차를 판매합니다.",
        "source_url": "https://example.com/b",
    })

    expect_rejection(
        invalid_supported_weak,
        "supported / weak 차단",
    )

    # 5. unknown / strong 차단
    invalid_unknown_strong = deepcopy(evaluation)

    target = invalid_unknown_strong["candidates"][0]["assessments"][0]

    target.update({
        "status": "unknown",
        "evidence_strength": "strong",
        "reason": "unknown인데 strong으로 잘못 지정",
        "evidence": None,
        "source_url": None,
    })

    expect_rejection(
        invalid_unknown_strong,
        "unknown / strong 차단",
    )

    # 6. 잘못된 evidence_strength 값 차단
    invalid_strength = deepcopy(evaluation)

    invalid_strength["candidates"][0]["assessments"][0][
        "evidence_strength"
    ] = "very_strong"

    expect_rejection(
        invalid_strength,
        "잘못된 evidence_strength 차단",
    )

    # 7. reason 누락 차단
    missing_reason = deepcopy(evaluation)

    del missing_reason["candidates"][0]["assessments"][0]["reason"]

    expect_rejection(
        missing_reason,
        "reason 누락 차단",
    )

    # --------------------------------------------------
    # unknown / weak은 근거를 유지해야 함
    # --------------------------------------------------

    weak_case = deepcopy(evaluation)

    # 첫 후보가 현재 뒤집힌 순서 때문에 candidates[1]에 있음
    weak_candidate = next(
        item
        for item in weak_case["candidates"]
        if item["candidate_id"] == candidates[0]["candidate_id"]
    )

    for assessment in weak_candidate["assessments"]:
        if assessment["criterion"] == "conversation_company":
            assessment.update({
                "status": "unknown",
                "evidence_strength": "weak",
                "reason": (
                    "편안한 공간이라는 단서는 있지만 "
                    "동행자와 대화하기 좋은 좌석 구조는 확인되지 않았습니다."
                ),
                "evidence": "편안하게 쉬어갈 수 있는 차 공간입니다.",
                "source_url": "https://example.com/a",
            })

    weak_merged = merge_initial_assessments(
        candidates,
        weak_case,
    )

    weak_assessment = next(
        assessment
        for assessment in weak_merged[0]["assessments"]
        if assessment["criterion"] == "conversation_company"
    )

    assert weak_assessment["status"] == "unknown"
    assert weak_assessment["evidence_strength"] == "weak"
    assert weak_assessment["evidence"] == (
        "편안하게 쉬어갈 수 있는 차 공간입니다."
    )
    assert weak_assessment["source_url"] == "https://example.com/a"

    print("통과: unknown / weak의 관련 근거 보존")

    # --------------------------------------------------
    # unknown / none은 근거가 없어야 함
    # --------------------------------------------------

    none_assessment = next(
        assessment
        for assessment in merged[1]["assessments"]
        if assessment["criterion"] == "guided_tasting"
    )

    assert none_assessment["status"] == "unknown"
    assert none_assessment["evidence_strength"] == "none"
    assert none_assessment["evidence"] is None
    assert none_assessment["source_url"] is None

    print("통과: unknown / none은 근거 없음")

    # --------------------------------------------------
    # 기존 ranking/selection 테스트
    # --------------------------------------------------

    selection = select_top_candidates(
        list(reversed(merged)),
        max_candidates=1,
    )

    assert len(selection["candidates"]) == 1
    assert len(selection["unselected_candidates"]) == 1

    assert (
        selection["candidates"][0]["candidate_id"]
        == candidates[0]["candidate_id"]
    )

    print("통과: fit 기준 정렬과 선정 수 제한")

    assert merge_initial_assessments(
        [],
        {"candidates": []},
    ) == []

    print("통과: 후보가 없어도 정상 처리")


if __name__ == "__main__":
    main()