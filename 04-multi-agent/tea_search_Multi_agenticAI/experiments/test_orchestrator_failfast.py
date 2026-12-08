
import asyncio

from main_orchestrator import run_pipeline


CALL_ORDER = []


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
        # 의도적으로 잘못된 Evaluation 결과 반환
        return {
            "candidates": [
                {
                    "name": "테스트 찻집",
                    "address": "테스트 주소",
                    "evaluations": [
                        {
                            "criterion": "rest",
                            "status": "supported",
                            "evidence_strength": "weak",
                            "reason": "근거가 부족합니다.",
                            "quote": None,
                            "source_url": None,
                        }
                    ],
                }
            ]
        }

    if stage_name == "reviewer":
        raise AssertionError(
            "Reviewer must not run after invalid evaluation"
        )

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
    ], f"Unexpected call order: {CALL_ORDER}"

    assert result["status"] == "error"
    assert result["stage"] == "evaluation"
    assert result["errors"]

    print("[PASS] Invalid Evaluation detected")
    print("[PASS] Reviewer execution prevented")
    print("[PASS] Pipeline stopped at Evaluation stage")
    print("\n[ALL FAIL-FAST TESTS PASSED]")


if __name__ == "__main__":
    asyncio.run(main())
