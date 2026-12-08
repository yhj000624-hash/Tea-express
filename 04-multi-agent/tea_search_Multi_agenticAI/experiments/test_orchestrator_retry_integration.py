
import asyncio
from unittest.mock import patch

from main_orchestrator import run_pipeline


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

CALL_ORDER = []


async def fake_sleep(seconds):
    pass


async def fake_runner(agent, input_data, stage_name):
    CALL_ORDER.append(stage_name)

    if stage_name == "intent":
        return {
            "location": None,
            "activities": [],
            "atmosphere": ["quiet"],
            "companions": [],
            "preferences": [],
        }   

    if stage_name == "search":
        search_attempts = CALL_ORDER.count("search")

        if search_attempts == 1:
            raise TimeoutError("Temporary Search timeout")

        return {
            "candidates": [
                {
                    "name": "테스트 찻집",
                    "address": "테스트 주소",
                    "evidence": [],
                    "unresolved_questions": [],
                }
            ]
        }

    if stage_name == "evaluation":
        return {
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

    if stage_name == "reviewer":
        return {
            "reviews": [
                {
                    "place_name": "테스트 찻집",
                    "criterion": criterion,
                    "review_status": "pass",
                    "review_reason": "구조 검증용 결과입니다.",
                }
                for criterion in CRITERIA
            ]
        }

    raise AssertionError(f"Unexpected stage: {stage_name}")


async def main():
    CALL_ORDER.clear()

    with patch(
        "orchestrator_retry.asyncio.sleep",
        new=fake_sleep,
    ):
        result = await run_pipeline(
            "조용한 전통 찻집을 찾아줘",
            agent_runner=fake_runner,
        )

    assert CALL_ORDER == [
        "intent",
        "search",
        "search",
        "evaluation",
        "reviewer",
    ], f"Unexpected call order: {CALL_ORDER}"

    assert result["status"] == "success"
    assert len(result["candidates"]) == 1

    print("[PASS] Search timeout detected")
    print("[PASS] Search Agent retried once")
    print("[PASS] Pipeline continued after successful retry")
    print("[PASS] Final output generated")
    print("\n[ALL RETRY INTEGRATION TESTS PASSED]")


if __name__ == "__main__":
    asyncio.run(main())
