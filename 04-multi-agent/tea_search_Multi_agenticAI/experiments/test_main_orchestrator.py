
import asyncio
import copy
from unittest import result
from unittest.mock import patch

from main_orchestrator import run_pipeline


CALL_ORDER = []


SEARCH_RESULT = {
    "candidates": [
        {
            "name": "테스트 찻집",
            "address": "테스트 주소",
            "evidence": [],
            "unresolved_questions": [],
        }
    ]
}

CRITERIA = [
    "tea_walk",
    "tea_exhibition_craft",
    "rest",
    "conversation_company",
    "korean_tea_learning",
    "korean_tea_experience",
    "tea_expertise",
    "guided_tasting",
]

EVALUATION_RESULT = {
    "candidates": [
        {
            "name": "테스트 찻집",
            "address": "테스트 주소",
            "evaluations": [
                {
                    "criterion": criterion,
                    "status": "unknown",
                    "evidence_strength": "none",
                    "reason": "근거가 확인되지 않았습니다.",
                    "quote": None,
                    "source_url": None,
                }
                for criterion in CRITERIA
            ],
        }
    ]
}

REVIEW_RESULT = {
    "reviews": [
        {
            "place_name": "테스트 찻집",
            "criterion": criterion,
            "review_status": "pass",
            "review_reason": "근거 부족에 따른 unknown 판단이 적절합니다.",
        }
        for criterion in CRITERIA
    ]
}


async def fake_runner(agent, input_data, stage_name):
    CALL_ORDER.append(stage_name)

    if stage_name == "intent":
        return {
            "location": None,
            "activities": [],
            "atmosphere": ["quiet"],
            "companions": [],
            "preferences": [],
            "preferred_criteria": [],
        }


    if stage_name == "search":
        return copy.deepcopy(SEARCH_RESULT)

    if stage_name == "evaluation":
        assert input_data == SEARCH_RESULT
        return copy.deepcopy(EVALUATION_RESULT)

    if stage_name == "reviewer":
        assert input_data["candidates"][0]["evaluations"][0][
            "source_verification_status"
        ] == "no_evidence"

        return copy.deepcopy(REVIEW_RESULT)

    raise AssertionError(f"Unexpected stage: {stage_name}")


async def main():
    CALL_ORDER.clear()

    # Agent 모듈은 import되지만 실제 API는 호출되지 않습니다.
    with patch(
        "orchestrator_source.verify_source_quote",
        side_effect=AssertionError("Unexpected source lookup"),
    ):
        result = await run_pipeline(
            "조용한 전통 찻집을 찾아줘",
            agent_runner=fake_runner,
        )

    assert CALL_ORDER == [
        "intent",
        "search",
        "evaluation",
        "reviewer",
    ], f"Unexpected call order: {CALL_ORDER}"

    assert result["status"] == "partial", result
    assert len(result["candidates"]) == 1

    assert result["candidates"][0]["recommendation_status"] == "unresolved"

    assert result["ranked_candidates"] == []

    assert result["candidates"][0]["recommendation_status"] == "unresolved"
    assert result["ranked_candidates"] == []

    print("[PASS] Intent -> Search -> Evaluation -> Reviewer execution order")
    print("[PASS] Source verification handles missing evidence")
    print("[PASS] Pipeline output structure")
    print("\n[ALL MAIN ORCHESTRATOR TESTS PASSED]")

async def test_main_orchestrator():
    await main()


if __name__ == "__main__":
    asyncio.run(main())