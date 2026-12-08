import json
from copy import deepcopy
from types import SimpleNamespace

from . import agent


def main():
    texts = [
        "B teahouse in Insadong.",
        "A teahouse offers tea.",
        "A teahouse in Insadong. Published 2013-03-26.",
    ]

    urls = [
        f"https://example.com/{i}"
        for i in range(3)
    ]

    candidate = {
        "candidate_id": "place_001",
        "name": "A",
        "address": None,

        "evidence": [
            {
                "field": "name",
                "quote": "A",
                "source_url": url,
            }
            for url in urls
        ],

        # 새 평가 구조에 맞춤
        "assessments": [
            {
                "segment": "S3",
                "criterion": "rest",
                "status": "unknown",
                "evidence_strength": "none",
                "reason": "휴식 적합성을 판단할 근거가 없습니다.",
                "evidence": None,
                "source_url": None,
            }
        ],
    }

    state = {
        "regions": ["Insadong"],
        "max_source_age_days": 365,

        "deduplicated_candidates": json.dumps({
            "candidates": [candidate]
        }),

        "search_results": json.dumps([
            {
                "response": {
                    "status": "success",
                    "results": [
                        {
                            "url": url,
                            "summary": text,
                        }
                        for url, text in zip(
                            urls,
                            texts,
                        )
                    ],
                }
            }
        ]),
    }

    ctx = SimpleNamespace(
        state=state
    )

    # --------------------------------------------------
    # 1. 초기 품질 검사 입력 생성
    # --------------------------------------------------

    quality_input = agent.build_quality_input(
        ctx,
        "deduplicated_candidates",
    )

    state["quality_input"] = json.dumps(
        quality_input
    )

    checks = []

    for i, text in enumerate(texts):
        checks.append({
            "candidate_id": "place_001",
            "source_id": f"source_{i + 1:03d}",

            "place_match": (
                "mismatched"
                if i == 0
                else "matched"
            ),

            "region_match": (
                "unknown"
                if i == 1
                else "matched"
            ),

            "quote": (
                None
                if i == 0
                else text
            ),

            "location_quote": (
                None
                if i == 1
                else "Insadong"
            ),

            "published_on": (
                "2013-03-26"
                if i == 2
                else None
            ),

            "date_quote": (
                "2013-03-26"
                if i == 2
                else None
            ),

            "reason": "Fixture judgment",
        })

    state["audit"] = json.dumps({
        "checks": checks
    })

    agent.apply_quality_checks(
        ctx,
        "deduplicated_candidates",
        "checked",
        "audit",
    )

    checked = json.loads(
        state["checked"]
    )["candidates"][0]

    assert [
        evidence["source_url"]
        for evidence in checked["evidence"]
    ] == [
        urls[2]
    ]

    assert (
        checked["evidence"][0]["source_age_days"]
        > 365
    )

    assert any(
        "365" in flag
        for flag in checked["quality_flags"]
    )

    assert len(
        checked["raw_sources"]
    ) == 3

    # 원본 candidate는 변경되면 안 됨
    assert (
        json.loads(
            state["deduplicated_candidates"]
        )["candidates"][0]
        == candidate
    )

    print(
        "PASS: mismatch excluded, unknown region excluded, "
        "old source flagged, originals preserved"
    )

    # --------------------------------------------------
    # 2. follow-up 대상 생성
    # --------------------------------------------------

    state["review_candidates"] = json.dumps({
        "candidates": [checked]
    })

    agent.select_follow_up_targets_step._func(
        ctx
    )

    target = json.loads(
        state["follow_up_targets"]
    )["targets"][0]

    # 품질 필터 후에도 follow-up 조사용 출처 정보는
    # 원본 raw_sources를 통해 유지되어야 함
    assert {
        evidence["source_url"]
        for evidence in target["evidence"]
    } == set(urls)

    # 새 priority 구조도 확인
    rest_assessment = next(
        assessment
        for assessment in target[
            "unknown_assessments"
        ]
        if assessment["criterion"] == "rest"
    )

    assert (
        rest_assessment["evidence_strength"]
        == "none"
    )

    assert (
        rest_assessment["follow_up_priority"]
        == "high"
    )

    print(
        "PASS: source URLs survive filtering "
        "and unknown / none becomes high priority"
    )

    # --------------------------------------------------
    # 3. 추가 조사 후 새 페이지 근거 추가
    # --------------------------------------------------

    checked["evidence"].append({
        "field": "additional_page_content",
        "quote": "NEW FULL PAGE BODY",
        "source_url": "https://example.com/new",
    })

    state["reassessment_candidates"] = json.dumps({
        "candidates": [checked]
    })

    again = agent.build_quality_input(
        ctx,
        "reassessment_candidates",
    )

    sources = again[
        "candidates"
    ][0]["sources"]

    assert any(
        source["content"]
        == "NEW FULL PAGE BODY"
        for source in sources
    )

    print(
        "PASS: new follow-up content "
        "is included in quality input"
    )

    # --------------------------------------------------
    # 4. 재품질검사 후 evidence가 좁아져도
    #    raw_sources는 전체 원문을 유지해야 함
    # --------------------------------------------------

    original_raw_sources = deepcopy(
        checked["raw_sources"]
    )

    checked["evidence"] = [{
        "field": "quality_checked_quote",
        "quote": "NEW",
        "source_url": "https://example.com/new",
    }]

    state["reassessment_candidates"] = json.dumps({
        "candidates": [checked]
    })

    third = agent.build_quality_input(
        ctx,
        "reassessment_candidates",
    )

    # Quality Agent 입력은 축소되어도 괜찮음
    assert any(
        source["content"] == "NEW"
        for source in third["candidates"][0]["sources"]
    )

    # 하지만 후보가 가진 원본 raw_sources는
    # build_quality_input 호출로 변경되면 안 됨
    after_candidate = json.loads(
        state["reassessment_candidates"]
    )["candidates"][0]

    assert (
        after_candidate["raw_sources"]
        == original_raw_sources
    )

    print(
        "PASS: quality input may be compact, "
        "while full raw_sources remain preserved"
    )

    # --------------------------------------------------
    # 5. 실제 원문에 없는 quote 사용 차단
    # --------------------------------------------------

    bad = deepcopy(
        checks
    )

    bad[2]["quote"] = (
        "INVENTED QUOTE"
    )

    state["quality_input"] = json.dumps(
        quality_input
    )

    state["audit"] = json.dumps({
        "checks": bad
    })

    try:
        agent.apply_quality_checks(
            ctx,
            "deduplicated_candidates",
            "invalid",
            "audit",
        )

    except ValueError:
        assert "invalid" not in state

    else:
        raise AssertionError(
            "Invented quotation accepted"
        )

    print(
        "PASS: invented quote blocked"
    )

    # --------------------------------------------------
    # 6. matched 자료는 evidence_scope = all
    # --------------------------------------------------

    matched_checks = deepcopy(checks)

    matched_checks[2]["evidence_quotes"] = [
        texts[2]
    ]

    state["quality_input"] = json.dumps(
        quality_input
    )

    state["audit"] = json.dumps({
        "checks": matched_checks
    })

    agent.apply_quality_checks(
        ctx,
        "deduplicated_candidates",
        "matched_scope_test",
        "audit",
    )

    matched_candidate = json.loads(
        state["matched_scope_test"]
    )["candidates"][0]

    assert matched_candidate["evidence"][0][
        "evidence_scope"
    ] == "all"

    print(
        "PASS: matched evidence gets all scope"
    )


    # --------------------------------------------------
    # 7. contextual 자료는 evidence_scope = s2_context
    # --------------------------------------------------

    contextual_checks = deepcopy(checks)

    contextual_checks[2]["place_match"] = (
        "contextual"
    )

    contextual_checks[2]["quote"] = None

    contextual_checks[2]["evidence_quotes"] = [
        texts[2]
    ]

    state["quality_input"] = json.dumps(
        quality_input
    )

    state["audit"] = json.dumps({
        "checks": contextual_checks
    })

    agent.apply_quality_checks(
        ctx,
        "deduplicated_candidates",
        "contextual_scope_test",
        "audit",
    )

    contextual_candidate = json.loads(
        state["contextual_scope_test"]
    )["candidates"][0]

    assert len(
        contextual_candidate["evidence"]
    ) == 1

    assert contextual_candidate[
        "evidence"
    ][0]["evidence_scope"] == "s2_context"

    print(
        "PASS: contextual evidence gets s2_context scope"
    )


if __name__ == "__main__":
    main()