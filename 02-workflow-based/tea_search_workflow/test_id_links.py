from copy import deepcopy

from .id_links import (
    prepare_assessment_input,
    resolve_assessments,
    prepare_plan_input,
    resolve_plan,
)
from .ranking import (
    FIT_CRITERIA,
    merge_initial_assessments,
)


def must_fail(function):
    try:
        function()
    except ValueError:
        return

    raise AssertionError(
        "잘못된 입력을 차단하지 못했습니다."
    )


def main():
    quote = (
        "조용히 대화를 나누기 좋은 공간입니다.\n"
        "좌석이 있습니다."
    )

    url = (
        "https://example.com/"
        "%ED%95%9C%EC%98%A5?x=1&y=2"
    )

    candidate = {
        "candidate_id": "place_001",
        "name": "테스트 찻집",
        "evidence": [{
            "quote": quote,
            "source_url": url,
        }],
        "raw_sources": [{
            "content": "평가에 사용하면 안 되는 원문"
        }],
        "assessments": [{
            "status": "supported"
        }],
    }

    data = {
        "candidates": [candidate]
    }

    original = deepcopy(data)

    # --------------------------------------------------
    # 1. 평가용 입력 준비
    # --------------------------------------------------

    prepared = prepare_assessment_input(data)

    # 원본을 변경하면 안 됨
    assert data == original

    # 평가 Agent에는 raw_sources와 이전 assessments를
    # 전달하지 않아야 함
    assert (
        "raw_sources"
        not in prepared["candidates"][0]
    )

    assert (
        "assessments"
        not in prepared["candidates"][0]
    )

    # evidence_id가 Python에서 생성됐는지 확인
    assert (
        prepared["candidates"][0]["evidence"][0]["evidence_id"]
        == "place_001:e001"
    )

    print(
        "PASS: assessment input uses clean evidence IDs"
    )

    # --------------------------------------------------
    # 2. 기본 평가 결과 생성
    #
    # conversation_company만 supported / strong
    # 나머지는 unknown / none
    # --------------------------------------------------

    assessments = []

    for segment, criteria in FIT_CRITERIA.items():
        for criterion in criteria:

            supported = (
                criterion == "conversation_company"
            )

            assessments.append({
                "segment": segment,
                "criterion": criterion,

                "status": (
                    "supported"
                    if supported
                    else "unknown"
                ),

                "evidence_strength": (
                    "strong"
                    if supported
                    else "none"
                ),

                "reason": (
                    "좌석과 대화 가능성이 직접 확인됩니다."
                    if supported
                    else "관련 근거가 없습니다."
                ),

                "evidence_id": (
                    "place_001:e001"
                    if supported
                    else None
                ),
            })

    output = {
        "candidates": [{
            "candidate_id": "place_001",
            "assessments": assessments,
        }]
    }

    # --------------------------------------------------
    # 3. evidence_id → 실제 quote / URL 복원
    # --------------------------------------------------

    resolved = resolve_assessments(
        prepared,
        output,
    )
    print("RESOLVED =", resolved)

    merged = merge_initial_assessments(
        [candidate],
        resolved,
    
    )
    
    print("MERGED ASSESSMENTS =", merged[0]["assessments"])

    assessment = next(
        item
        for item in merged[0]["assessments"]
        if item["criterion"] == "conversation_company"
    )

    assert assessment["status"] == "supported"
    assert assessment["evidence_strength"] == "strong"

    assert assessment["evidence"] == quote
    assert assessment["source_url"] == url

    assert (
        assessment["reason"]
        == "좌석과 대화 가능성이 직접 확인됩니다."
    )

    assert merged[0]["fit"]["supported"] == 1

    print(
        "PASS: evidence ID preserves quote, URL, strength, and reason"
    )

    # --------------------------------------------------
    # 4. 다른 후보의 evidence_id 사용 차단
    # --------------------------------------------------

    bad = deepcopy(output)

    supported_item = next(
        item
        for item in bad["candidates"][0]["assessments"]
        if item["status"] == "supported"
    )

    supported_item["evidence_id"] = (
        "place_002:e001"
    )

    must_fail(
        lambda: resolve_assessments(
            prepared,
            bad,
        )
    )

    print(
        "PASS: other candidate evidence ID blocked"
    )

    # --------------------------------------------------
    # 5. 평가 항목 누락 차단
    # --------------------------------------------------

    missing = deepcopy(output)

    missing["candidates"][0]["assessments"].pop()

    must_fail(
        lambda: merge_initial_assessments(
            [candidate],
            resolve_assessments(
                prepared,
                missing,
            ),
        )
    )

    print(
        "PASS: missing assessment still blocked"
    )

    # --------------------------------------------------
    # 6. unknown / weak
    #
    # weak은 관련 근거가 있으므로 evidence_id가 필요
    # --------------------------------------------------

    weak_output = deepcopy(output)

    weak_item = next(
        item
        for item in weak_output["candidates"][0]["assessments"]
        if item["criterion"] == "rest"
    )

    weak_item.update({
        "status": "unknown",
        "evidence_strength": "weak",
        "reason": (
            "조용하고 좌석이 있다는 단서는 있지만 "
            "실제로 편안하게 오래 머물 수 있는지는 "
            "충분히 확인되지 않습니다."
        ),
        "evidence_id": "place_001:e001",
    })

    weak_resolved = resolve_assessments(
        prepared,
        weak_output,
    )

    weak_assessment = next(
        item
        for item in weak_resolved[
            "candidates"
        ][0]["assessments"]
        if item["criterion"] == "rest"
    )

    assert weak_assessment["status"] == "unknown"

    assert (
        weak_assessment["evidence_strength"]
        == "weak"
    )

    assert weak_assessment["evidence"] == quote
    assert weak_assessment["source_url"] == url

    print(
        "PASS: unknown / weak keeps its evidence ID and source"
    )

    # --------------------------------------------------
    # 7. unknown / weak인데 evidence_id가 없으면 차단
    # --------------------------------------------------

    weak_without_evidence = deepcopy(
        weak_output
    )

    weak_item = next(
        item
        for item in weak_without_evidence[
            "candidates"
        ][0]["assessments"]
        if item["criterion"] == "rest"
    )

    weak_item["evidence_id"] = None

    must_fail(
        lambda: resolve_assessments(
            prepared,
            weak_without_evidence,
        )
    )

    print(
        "PASS: unknown / weak requires evidence ID"
    )

    # --------------------------------------------------
    # 8. unknown / none
    #
    # 근거가 없으므로 evidence_id는 None이어야 함
    # --------------------------------------------------

    none_output = deepcopy(output)

    none_resolved = resolve_assessments(
        prepared,
        none_output,
    )

    none_item = next(
        item
        for item in none_resolved[
            "candidates"
        ][0]["assessments"]
        if item["criterion"] == "guided_tasting"
    )

    assert none_item["status"] == "unknown"

    assert (
        none_item["evidence_strength"]
        == "none"
    )

    assert none_item["evidence"] is None
    assert none_item["source_url"] is None

    print(
        "PASS: unknown / none has no evidence"
    )

    # --------------------------------------------------
    # 9. unknown / none인데 evidence_id를 넣으면 차단
    # --------------------------------------------------

    none_with_evidence = deepcopy(
        output
    )

    none_item = next(
        item
        for item in none_with_evidence[
            "candidates"
        ][0]["assessments"]
        if item["criterion"] == "guided_tasting"
    )

    none_item["evidence_id"] = (
        "place_001:e001"
    )

    must_fail(
        lambda: resolve_assessments(
            prepared,
            none_with_evidence,
        )
    )

    print(
        "PASS: unknown / none cannot use evidence ID"
    )

    # --------------------------------------------------
    # 10. supported / weak 조합 차단
    # --------------------------------------------------

    invalid_supported = deepcopy(
        output
    )

    supported_item = next(
        item
        for item in invalid_supported[
            "candidates"
        ][0]["assessments"]
        if item["criterion"] == "conversation_company"
    )

    supported_item[
        "evidence_strength"
    ] = "weak"

    must_fail(
        lambda: resolve_assessments(
            prepared,
            invalid_supported,
        )
    )

    print(
        "PASS: supported / weak blocked"
    )

    # --------------------------------------------------
    # 11. reason 누락 차단
    # --------------------------------------------------

    missing_reason = deepcopy(output)

    del missing_reason[
        "candidates"
    ][0]["assessments"][0]["reason"]

    must_fail(
        lambda: resolve_assessments(
            prepared,
            missing_reason,
        )
    )

    print(
        "PASS: missing reason blocked"
    )

    # --------------------------------------------------
    # 12. follow-up source ID
    # --------------------------------------------------

    targets = {
        "targets": [{
            "place_id": "place_001",
            "name": "테스트 찻집",

            "evidence": [{
                "source_url": url,
                "quote": quote,
            }],

            "unknown_assessments": [{
                "criterion": "rest",
                "status": "unknown",
                "evidence_strength": "weak",
                "follow_up_priority": "medium",
            }],
        }]
    }

    plan_input = prepare_plan_input(
        targets
    )

    plan = {
        "plans": [{
            "place_id": "place_001",
            "reason": "본문 확인",

            "actions": [{
                "action": "read_page",
                "query": None,
                "source_id": "place_001:s001",
                "target_criteria": [
                    "rest"
                ],
            }],
        }]
    }

    restored = resolve_plan(
        plan_input,
        plan,
    )

    assert (
        restored["plans"][0]
        ["actions"][0]["url"]
        == url
    )

    print(
        "PASS: source ID restores exact encoded URL"
    )

    # --------------------------------------------------
    # 13. 다른 후보 source_id 차단
    # --------------------------------------------------

    bad_plan = deepcopy(plan)

    bad_plan[
        "plans"
    ][0]["actions"][0]["source_id"] = (
        "place_002:s001"
    )

    must_fail(
        lambda: resolve_plan(
            plan_input,
            bad_plan,
        )
    )

    print(
        "PASS: other candidate source ID blocked"
    )

    # --------------------------------------------------
    # 14. s2_context 근거는 S2에서 사용 가능
    # --------------------------------------------------

    contextual_data = deepcopy(data)

    contextual_data["candidates"][0]["evidence"][0][
        "evidence_scope"
    ] = "s2_context"

    contextual_prepared = prepare_assessment_input(
        contextual_data
    )

    contextual_output = deepcopy(output)

    conversation_item = next(
        item
        for item in contextual_output["candidates"][0]["assessments"]
        if item["criterion"] == "conversation_company"
    )

    conversation_item.update({
        "status": "unknown",
        "evidence_strength": "none",
        "reason": "관련 근거가 없습니다.",
        "evidence_id": None,
    })

    walk_item = next(
        item
        for item in contextual_output["candidates"][0]["assessments"]
        if item["criterion"] == "tea_walk"
    )

    walk_item.update({
        "status": "supported",
        "evidence_strength": "moderate",
        "reason": "주변 산책 맥락이 확인됩니다.",
        "evidence_id": "place_001:e001",
    })

    contextual_resolved = resolve_assessments(
        contextual_prepared,
        contextual_output,
    )

    resolved_walk = next(
        item
        for item in contextual_resolved["candidates"][0]["assessments"]
        if item["criterion"] == "tea_walk"
    )

    assert resolved_walk["evidence"] == quote
    assert resolved_walk["source_url"] == url

    print(
        "PASS: s2_context evidence allowed for S2"
    )


    # --------------------------------------------------
    # 15. s2_context 근거를 S3에서 사용하면 차단
    # --------------------------------------------------

    invalid_contextual = deepcopy(
        contextual_output
    )

    walk_item = next(
        item
        for item in invalid_contextual["candidates"][0]["assessments"]
        if item["criterion"] == "tea_walk"
    )

    walk_item.update({
        "status": "unknown",
        "evidence_strength": "none",
        "reason": "관련 근거가 없습니다.",
        "evidence_id": None,
    })

    rest_item = next(
        item
        for item in invalid_contextual["candidates"][0]["assessments"]
        if item["criterion"] == "rest"
    )

    rest_item.update({
        "status": "supported",
        "evidence_strength": "moderate",
        "reason": "S2 전용 근거를 rest에 잘못 사용한 테스트입니다.",
        "evidence_id": "place_001:e001",
    })

    must_fail(
        lambda: resolve_assessments(
            contextual_prepared,
            invalid_contextual,
        )
    )

    print(
        "PASS: s2_context evidence blocked outside S2"
    )

    # --------------------------------------------------
    # 16. 빈 입력 처리
    # --------------------------------------------------

    assert resolve_assessments(
        {"candidates": []},
        {"candidates": []},
    ) == {
        "candidates": []
    }

    assert resolve_plan(
        {"targets": []},
        {"plans": []},
    ) == {
        "plans": []
    }

    print(
        "PASS: empty inputs handled"
    )


if __name__ == "__main__":
    main()