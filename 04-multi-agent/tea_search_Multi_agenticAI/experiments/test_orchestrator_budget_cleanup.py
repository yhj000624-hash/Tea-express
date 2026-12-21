
import asyncio
from unittest import result

from main_orchestrator import run_pipeline
from orchestrator_tool_budget import (
    activate_tool_budget,
    deactivate_tool_budget,
    budgeted_search,
)


SEARCH_CALLS = []


@budgeted_search
def fake_search(query):
    SEARCH_CALLS.append(query)
    return {"results": []}


async def failing_runner(agent, input_data, stage_name):
    if stage_name == "intent":
        return {
            "location": "Seoul",
            "activities": [],
            "atmosphere": [],
            "companions": [],
            "preferences": [],
            "preferred_criteria": [],
        }

    if stage_name == "search":
        for i in range(7):
            fake_search(f"query {i}")

    raise AssertionError("Unexpected execution")


async def empty_search_runner(agent, input_data, stage_name):
    if stage_name == "intent":
        return {
            "location": "Seoul",
            "activities": [],
            "atmosphere": [],
            "companions": [],
            "preferences": [],
            "preferred_criteria": [],
        }

    if stage_name == "search":
        fake_search("normal search")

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

    raise AssertionError("Later agents should not run")


async def test_cleanup_after_budget_error():
    SEARCH_CALLS.clear()

    result = await run_pipeline(
        "서울에서 전통 찻집을 찾아줘",
        agent_runner=failing_runner,
    )

    assert result["status"] == "error"
    assert result["stage"] == "budget"
    assert len(SEARCH_CALLS) == 6

    # 파이프라인 종료 후 활성 예산이 남아 있지 않아야 합니다.
    fake_search("outside pipeline")

    assert len(SEARCH_CALLS) == 7

    print("[PASS] Budget context cleaned after error")


async def test_cleanup_after_normal_return():
    SEARCH_CALLS.clear()

    result = await run_pipeline(
        "서울에서 전통 찻집을 찾아줘",
        agent_runner=empty_search_runner,
    )

    # Search가 빈 후보 목록을 반환하면 이후 검증 또는
    # 최종 결정 단계에서 종료될 수 있습니다.
    assert result["status"] == "error"
    assert result["stage"] == "search"

    fake_search("outside pipeline")

    assert len(SEARCH_CALLS) == 2

    print("[PASS] Budget context cleaned after normal return")


async def test_new_pipeline_gets_fresh_budget():
    SEARCH_CALLS.clear()

    for _ in range(2):
        result = await run_pipeline(
            "서울에서 전통 찻집을 찾아줘",
            agent_runner=failing_runner,
        )

        assert result["status"] == "error"
        assert result["stage"] == "budget"

    assert len(SEARCH_CALLS) == 12

    print("[PASS] New pipeline receives fresh budget")


async def main():
    await test_cleanup_after_budget_error()
    await test_cleanup_after_normal_return()
    await test_new_pipeline_gets_fresh_budget()

    print("\n[ALL BUDGET CLEANUP TESTS PASSED]")


if __name__ == "__main__":
    asyncio.run(main())
