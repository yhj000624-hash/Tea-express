import asyncio
from unittest.mock import patch

from main_orchestrator import run_pipeline
from orchestrator_budget import BudgetExceededError
from orchestrator_tool_budget import (
    budgeted_search,
    budgeted_page_read,
)


SEARCH_CALLS = []
PAGE_CALLS = []
AGENT_CALLS = []


@budgeted_search
def fake_search(query):
    SEARCH_CALLS.append(query)
    return {"results": []}


@budgeted_page_read
def fake_page_read(url):
    PAGE_CALLS.append(url)
    return {"content": "Test page"}


async def fake_runner(agent, input_data, stage_name):
    AGENT_CALLS.append(stage_name)

    if stage_name == "search":
        for i in range(7):
            fake_search(f"query {i}")

        raise AssertionError(
            "Seventh search should have been blocked"
        )

    raise AssertionError(
        f"Unexpected Agent execution: {stage_name}"
    )



async def main():
    SEARCH_CALLS.clear()
    PAGE_CALLS.clear()
    AGENT_CALLS.clear()

    result = await run_pipeline(
        "서울에서 전통 찻집을 찾아줘",
        agent_runner=fake_runner,
    )

    assert len(SEARCH_CALLS) == 6, SEARCH_CALLS
    assert len(PAGE_CALLS) == 0, PAGE_CALLS
    assert AGENT_CALLS == ["search"], AGENT_CALLS

    assert result["status"] == "error", result
    assert result["stage"] == "budget", result
    assert result["agent"] == "search", result

    assert any(
        "budget exceeded" in error.lower()
        for error in result["errors"]
    ), result

    print("[PASS] Shared search budget activated")
    print("[PASS] Six searches allowed")
    print("[PASS] Seventh search blocked")
    print("[PASS] Evaluation and Reviewer prevented")
    print("[PASS] Structured budget error returned")
    print("\n[ALL TOOL BUDGET INTEGRATION TESTS PASSED]")


if __name__ == "__main__":
    asyncio.run(main())
