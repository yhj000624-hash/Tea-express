import asyncio

from main_orchestrator import run_pipeline


CALL_ORDER = []


async def fake_runner(agent, input_data, stage_name):
    CALL_ORDER.append(stage_name)

    # Intent Agent Mock 추가
    if stage_name == "intent":
        return {
            "location": None,
            "activities": [],
            "atmosphere": ["quiet"],
            "companions": [],
            "preferences": [],
        }
    
    if stage_name == "search":
        # 의도적으로 잘못된 Search 결과
        return {
            "candidates": [
                {
                    "name": "",
                    "address": "",
                    "evidence": [],
                    "unresolved_questions": [],
                }
            ]
        }

    if stage_name == "evaluation":
        raise AssertionError(
            "Evaluation must not run after invalid Search"
        )

    if stage_name == "reviewer":
        raise AssertionError(
            "Reviewer must not run after invalid Search"
        )

    raise AssertionError(f"Unexpected stage: {stage_name}")


async def main():
    CALL_ORDER.clear()

    result = await run_pipeline(
        "조용한 전통 찻집을 찾아줘",
        agent_runner=fake_runner,
    )

    assert CALL_ORDER == ["intent", "search"], (
        f"Unexpected call order: {CALL_ORDER}"
    )

    assert result["status"] == "error"
    assert result["stage"] == "search"
    assert result["errors"]

    print("[PASS] Invalid Search detected")
    print("[PASS] Evaluation execution prevented")
    print("[PASS] Reviewer execution prevented")
    print("[PASS] Pipeline stopped at Search stage")
    print("\n[ALL SEARCH FAIL-FAST TESTS PASSED]")


if __name__ == "__main__":
    asyncio.run(main())
