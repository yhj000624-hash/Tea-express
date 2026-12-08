
import asyncio

from main_orchestrator import run_pipeline


CALL_ORDER = []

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
                    "review_status": (
                        "approved"
                        if criterion == "rest"
                        else "pass"
                    ),
                    "review_reason": "테스트용 판단입니다.",
                }
                for criterion in CRITERIA
            ]
        }

    raise AssertionError(f"Unexpected stage: {stage_name}")


async def main():
    CALL_ORDER.clear()

    result = await run_pipeline(
        "조용한 전통 찻집을 찾아줘",
        agent_runner=fake_runner,
    )

    assert CALL_ORDER == [
        "intent",
        "search",
        "evaluation",
        "reviewer",
    ]

    assert result["status"] == "error"
    assert result["stage"] == "validation"
    assert result["errors"]

    assert any(
        "invalid review_status" in error
        for error in result["errors"]
    )

    # 잘못된 Reviewer 결과로 추천이 생성되지 않아야 합니다.
    assert not result.get("candidates")

    print("[PASS] Invalid Reviewer status detected")
    print("[PASS] Pipeline stopped at validation stage")
    print("[PASS] Final recommendations prevented")
    print("\n[ALL REVIEWER FAIL-FAST TESTS PASSED]")


if __name__ == "__main__":
    asyncio.run(main())
