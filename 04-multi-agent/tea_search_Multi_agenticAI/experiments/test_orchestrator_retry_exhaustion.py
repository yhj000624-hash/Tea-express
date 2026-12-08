
import asyncio
from unittest.mock import patch

from main_orchestrator import run_pipeline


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
        raise TimeoutError("Search service unavailable")

    raise AssertionError(
        f"Unexpected Agent execution: {stage_name}"
    )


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
    ], f"Unexpected execution order: {CALL_ORDER}"

    assert result["status"] == "error"
    assert result["stage"] == "retry"
    assert result["agent"] == "search"

    assert any(
        "failed after 2 attempts" in error
        for error in result["errors"]
    )

    print("[PASS] Search Agent attempted exactly twice")
    print("[PASS] Retry exhaustion detected")
    print("[PASS] Evaluation and Reviewer execution prevented")
    print("[PASS] Structured retry error returned")
    print("\n[ALL RETRY EXHAUSTION TESTS PASSED]")


if __name__ == "__main__":
    asyncio.run(main())
