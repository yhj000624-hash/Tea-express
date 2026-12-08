
import asyncio

from main_orchestrator import run_pipeline
from orchestrator_tool_budget import (
    budgeted_page_read,
)


PAGE_CALLS = []
AGENT_CALLS = []


@budgeted_page_read
def fake_page_read(url):
    PAGE_CALLS.append(url)
    return {"content": "Test page content"}


async def fake_runner(agent, input_data, stage_name):
    AGENT_CALLS.append(stage_name)

    if stage_name == "intent":
        return {
            "location": "Seoul",
            "activities": [],
            "atmosphere": [],
            "companions": [],
            "preferences": [],
        }

    if stage_name == "search":
        for i in range(7):
            fake_page_read(f"https://example.com/page/{i}")

        raise AssertionError(
            "Seventh page read should have been blocked"
        )

    raise AssertionError(
        f"Unexpected Agent execution: {stage_name}"
    )


async def main():
    PAGE_CALLS.clear()
    AGENT_CALLS.clear()

    result = await run_pipeline(
        "서울에서 전통 찻집을 찾아줘",
        agent_runner=fake_runner,
    )

    assert len(PAGE_CALLS) == 6, PAGE_CALLS
    assert AGENT_CALLS == ["intent", "search"], AGENT_CALLS

    assert result["status"] == "error", result
    assert result["stage"] == "budget", result
    assert result["agent"] == "search", result

    assert any(
        "budget exceeded" in error.lower()
        for error in result["errors"]
    ), result

    print("[PASS] Shared page-read budget activated")
    print("[PASS] Six page reads allowed")
    print("[PASS] Seventh page read blocked")
    print("[PASS] Evaluation and Reviewer prevented")
    print("[PASS] Structured budget error returned")
    print("\n[ALL PAGE BUDGET INTEGRATION TESTS PASSED]")


if __name__ == "__main__":
    asyncio.run(main())
