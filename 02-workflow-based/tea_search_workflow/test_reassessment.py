import json
from copy import deepcopy
from types import SimpleNamespace

from . import agent
from .ranking import FIT_CRITERIA, merge_initial_assessments


def make_assessments(supported=None):
    """
    기본은 모두 unknown / none이고,
    전달한 항목만 supported / moderate로 만듭니다.
    """
    supported = supported or {}

    assessments = []

    for segment, criteria in FIT_CRITERIA.items():
        for criterion in criteria:
            source = supported.get(criterion)

            assessments.append({
                "segment": segment,
                "criterion": criterion,
                "status": "supported" if source else "unknown",
                "evidence_strength": "moderate" if source else "none",
                "reason": (
                    "구체적인 근거가 확인되어 기준을 뒷받침합니다."
                    if source
                    else "관련 근거가 없습니다."
                ),
                "evidence": source[0] if source else None,
                "source_url": source[1] if source else None,
            })

    return assessments


def main():
    a_url = "https://example.com/a"
    b_url = "https://example.com/b"

    a_quote = "차를 마시며 쉬어갈 수 있는 공간입니다."
    b_quote = "휴식을 취하거나 동행과 대화하며 차를 즐길 수 있습니다."

    # --------------------------------------------------
    # 1. 초기 상태
    # A는 supported 1개, B는 0개
    # --------------------------------------------------

    candidates = [
        {
            "candidate_id": "place_001",
            "name": "테스트 A",
            "address": None,
            "discovered_by": [],
            "collection_status": "pending",
            "evidence": [{
                "field": "휴식",
                "quote": a_quote,
                "source_url": a_url,
            }],
        },
        {
            "candidate_id": "place_002",
            "name": "테스트 B",
            "address": None,
            "discovered_by": [],
            "collection_status": "pending",
            "evidence": [],
        },
    ]

    initial = merge_initial_assessments(
        candidates,
        {
            "candidates": [
                {
                    "candidate_id": "place_001",
                    "assessments": make_assessments({
                        "rest": (a_quote, a_url),
                    }),
                },
                {
                    "candidate_id": "place_002",
                    "assessments": make_assessments(),
                },
            ]
        },
    )

    selection = {
        "candidates": initial,
        "unselected_candidates": [],
        "selection_method": "initial_fit_ranking",
        "max_candidates": 5,
    }

    # --------------------------------------------------
    # 2. B의 추가 검색에서 새 근거를 얻었다고 가정
    # --------------------------------------------------

    investigation = {
        "records": [{
            "place_id": "place_002",
            "action": {
                "action": "search",
                "target_criteria": [
                    "rest",
                    "conversation_company",
                ],
            },
            "received_at": "2026-09-18T00:00:00+00:00",
            "used": 1,
            "response": {
                "status": "success",
                "results": [{
                    "summary": b_quote,
                    "url": b_url,
                }],
            },
        }],
        "stops": [{
            "place_id": "place_002",
            "reason": "plan_completed",
            "plan_reason": "휴식 및 동행 대화 적합성 확인",
            "used": 1,
        }],
    }

    state = {
        "review_candidates": json.dumps(selection),
        "follow_up_results": json.dumps(investigation),
    }

    context = SimpleNamespace(state=state)

    # 현재 설치된 ADK 노드의 내부 함수만 실행
    agent.prepare_reassessment_step._func(context)

    prepared = json.loads(
        state["reassessment_candidates"]
    )

    prepared_by_id = {
        item["candidate_id"]: item
        for item in prepared["candidates"]
    }

    assert (
        prepared_by_id["place_001"]["evidence"]
        == initial[0]["evidence"]
    )

    assert (
        prepared_by_id["place_002"]["evidence"][0]["quote"]
        == b_quote
    )

    # 원래 initial 데이터는 변경되지 않아야 함
    assert initial[1]["evidence"] == []

    print(
        "통과: 추가 근거를 해당 ID에 연결하고 초기 자료 보존"
    )

    # --------------------------------------------------
    # 3. 모델 대신 가짜 재평가 결과 제공
    # --------------------------------------------------
    # 순서를 뒤집어도 ID로 연결되어야 함

    state["reassessments"] = json.dumps({
        "candidates": [
            {
                "candidate_id": "place_002",
                "assessments": make_assessments({
                    "rest": (b_quote, b_url),
                    "conversation_company": (
                        b_quote,
                        b_url,
                    ),
                }),
            },
            {
                "candidate_id": "place_001",
                "assessments": make_assessments({
                    "rest": (a_quote, a_url),
                }),
            },
        ]
    })

    agent.finalize_results_step._func(context)

    final = json.loads(
        state["final_results"]
    )

    # --------------------------------------------------
    # 4. ranking 변화
    # --------------------------------------------------

    assert final["ranking_before_follow_up"] == [
        "place_001",
        "place_002",
    ]

    assert final["ranking_after_follow_up"] == [
        "place_002",
        "place_001",
    ]

    print(
        "통과: 추가 근거 반영 후 B가 A보다 앞으로 재정렬"
    )

    # --------------------------------------------------
    # 5. 이전 평가와 최종 fit 보존
    # --------------------------------------------------

    b = final["candidates"][0]

    assert b["fit"]["supported"] == 2
    assert b["fit_before_follow_up"]["supported"] == 0

    assert (
        b["assessments_before_follow_up"]
        == initial[1]["assessments"]
    )

    assert b["collection_status"] == "pending"

    assert (
        json.loads(state["review_candidates"])
        == selection
    )

    print(
        "통과: 이전 평가 보존, fit 재집계, 수집 상태 유지"
    )

    # --------------------------------------------------
    # 6. evidence_strength 변화 기록
    # --------------------------------------------------

    assert b["assessment_change_count"] == 2

    changes_by_criterion = {
        item["criterion"]: item
        for item in b["assessment_changes"]
    }

    assert set(changes_by_criterion) == {
        "rest",
        "conversation_company",
    }

    rest_change = changes_by_criterion["rest"]

    assert rest_change["before_status"] == "unknown"
    assert (
        rest_change["before_evidence_strength"]
        == "none"
    )

    assert rest_change["after_status"] == "supported"
    assert (
        rest_change["after_evidence_strength"]
        == "moderate"
    )

    conversation_change = changes_by_criterion[
        "conversation_company"
    ]

    assert (
        conversation_change["before_status"]
        == "unknown"
    )

    assert (
        conversation_change["before_evidence_strength"]
        == "none"
    )

    assert (
        conversation_change["after_status"]
        == "supported"
    )

    assert (
        conversation_change["after_evidence_strength"]
        == "moderate"
    )

    print(
        "통과: status와 evidence_strength 변화 기록"
    )

    # --------------------------------------------------
    # 7. 변화가 없는 A는 assessment_changes가 없어야 함
    # --------------------------------------------------

    a = next(
        candidate
        for candidate in final["candidates"]
        if candidate["candidate_id"] == "place_001"
    )

    assert a["assessment_change_count"] == 0
    assert a["assessment_changes"] == []

    print(
        "통과: 변화가 없는 후보는 assessment_changes가 비어 있음"
    )

    # --------------------------------------------------
    # 8. 확보하지 않은 인용문은 재평가에서도 차단
    # --------------------------------------------------

    invalid = json.loads(
        state["reassessments"]
    )

    invalid["candidates"][0]["assessments"][0].update({
        "status": "supported",
        "evidence_strength": "strong",
        "reason": "실제로 확보하지 않은 근거를 사용했습니다.",
        "evidence": "실제로 확보하지 않은 문구",
        "source_url": b_url,
    })

    invalid_state = deepcopy(state)

    invalid_state["reassessments"] = json.dumps(
        invalid
    )

    try:
        agent.finalize_results_step._func(
            SimpleNamespace(
                state=invalid_state
            )
        )

    except ValueError:
        print(
            "통과: 확보하지 않은 근거를 사용한 재평가 차단"
        )

    else:
        raise AssertionError(
            "잘못된 인용문이 차단되지 않았습니다."
        )


if __name__ == "__main__":
    main()