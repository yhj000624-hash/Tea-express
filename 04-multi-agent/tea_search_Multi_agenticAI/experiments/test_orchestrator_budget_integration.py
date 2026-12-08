
import asyncio
from unittest.mock import patch

from main_orchestrator import run_pipeline
from orchestrator_budget import ExecutionBudget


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

    raise AssertionError(
        f"{stage_name} must not run when its budget is exhausted"
    )


async def main():
    CALL_ORDER.clear()

    # 실제 실행 예산 클래스의 동작을 유지하면서
    # Search Agent의 예산을 미리 소진시킵니다.
    original_budget = ExecutionBudget

    def exhausted_budget():
        budget = original_budget(max_agent_attempts=1)
        budget.use_agent_attempt("search")
        return budget

    with patch(
        "main_orchestrator.ExecutionBudget",
        side_effect=exhausted_budget,
    ):
        result = await run_pipeline(
            "조용한 전통 찻집을 찾아줘",
            agent_runner=fake_runner,
        )

    assert CALL_ORDER == ["intent"], (
        f"Unexpected Agent execution: {CALL_ORDER}"
    )

    assert result["status"] == "error"
    assert result["stage"] == "budget"
    assert result["agent"] == "search"

    assert any(
        "budget exceeded" in error.lower()
        for error in result["errors"]
    )

    print("[PASS] Exhausted budget detected")
    print("[PASS] Search Agent execution prevented")
    print("[PASS] Budget error returned correctly")
    print("\n[ALL BUDGET INTEGRATION TESTS PASSED]")


if __name__ == "__main__":
    asyncio.run(main())
