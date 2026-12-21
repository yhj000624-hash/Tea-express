
import asyncio

from main_orchestrator import run_pipeline
from intent_analysis import validate_search_intent

async def test_intent_handoff():
    """Valid Intent must be passed to Search Agent."""

    call_order = []
    user_request = "서울에서 친구와 조용히 차를 배우고 싶어"

    expected_intent = {
        "location": "Seoul",
        "activities": ["korean_tea_learning"],
        "atmosphere": ["quiet"],
        "companions": ["friend"],
        "preferences": [],
        "preferred_criteria": ["korean_tea_learning"],
    }

    async def fake_runner(agent, input_data, stage_name):
        call_order.append(stage_name)

        if stage_name == "intent":
            assert input_data["user_request"] == user_request
            return expected_intent

        if stage_name == "search":
            assert input_data["user_request"] == user_request
            assert input_data["search_intent"] == expected_intent

            # Intentionally invalid Search output:
            # stop after verifying the handoff.
            return {"candidates": "invalid"}

        raise AssertionError(
            f"Unexpected stage: {stage_name}"
        )

    result = await run_pipeline(
        user_request,
        agent_runner=fake_runner,
    )

    assert call_order == ["intent", "search"], call_order
    assert result["status"] == "error", result
    assert result["stage"] == "search", result

    print("[PASS] Intent executed before Search")
    print("[PASS] Original request preserved")
    print("[PASS] Valid Intent passed to Search")


async def test_intent_failfast():
    """Invalid Intent must stop the pipeline."""

    call_order = []

    async def fake_runner(agent, input_data, stage_name):
        call_order.append(stage_name)

        if stage_name == "intent":
            return {
                "location": "Seoul",
                "activities": "invalid_type",
                "atmosphere": [],
                "companions": [],
                "preferences": [],
            }

        raise AssertionError(
            f"{stage_name} must not execute"
        )

    result = await run_pipeline(
        "서울에서 전통차 체험을 하고 싶어",
        agent_runner=fake_runner,
    )

    assert call_order == ["intent"], call_order
    assert result["status"] == "error", result
    assert result["stage"] == "intent", result
    assert result["errors"], result

    print("[PASS] Invalid Intent detected")
    print("[PASS] Search execution prevented")
    print("[PASS] Intent Fail-fast working")

async def test_intent_budget_exhaustion():
    """Intent 예산 소진 시 Agent 실행을 차단합니다."""

    from unittest.mock import patch
    from orchestrator_budget import ExecutionBudget

    call_order = []
    original_budget = ExecutionBudget

    def exhausted_budget():
        budget = original_budget(max_agent_attempts=1)
        budget.use_agent_attempt("intent")
        return budget

    async def fake_runner(agent, input_data, stage_name):
        call_order.append(stage_name)
        raise AssertionError(
            "Agent must not run when intent budget is exhausted"
        )

    with patch(
        "main_orchestrator.ExecutionBudget",
        side_effect=exhausted_budget,
    ):
        result = await run_pipeline(
            "서울에서 조용한 전통 찻집을 찾아줘",
            agent_runner=fake_runner,
        )

    assert call_order == [], call_order
    assert result["status"] == "error", result
    assert result["stage"] == "budget", result
    assert result["agent"] == "intent", result

    assert any(
        "budget exceeded" in error.lower()
        for error in result["errors"]
    ), result

    print("[PASS] Intent budget exhaustion detected")
    print("[PASS] Intent execution blocked")

async def test_intent_retry_exhaustion():
    """Intent Agent가 반복 실패하면 파이프라인을 종료합니다."""

    from unittest.mock import patch

    call_order = []

    async def fake_sleep(seconds):
        pass

    async def fake_runner(agent, input_data, stage_name):
        call_order.append(stage_name)

        if stage_name == "intent":
            raise TimeoutError("Intent service unavailable")

        raise AssertionError(
            f"Unexpected Agent execution: {stage_name}"
        )

    with patch(
        "orchestrator_retry.asyncio.sleep",
        new=fake_sleep,
    ):
        result = await run_pipeline(
            "서울에서 조용한 전통 찻집을 찾아줘",
            agent_runner=fake_runner,
        )

    assert call_order == [
        "intent",
        "intent",
    ], call_order

    assert result["status"] == "error", result
    assert result["stage"] == "retry", result
    assert result["agent"] == "intent", result

    assert any(
        "failed after 2 attempts" in error
        for error in result["errors"]
    ), result

    print("[PASS] Intent attempted exactly twice")
    print("[PASS] Intent retry exhaustion detected")
    print("[PASS] Search execution prevented")

async def main():
    await test_intent_handoff()
    await test_intent_failfast()
    await test_intent_budget_exhaustion()
    await test_intent_retry_exhaustion()

    print("\n[ALL INTENT INTEGRATION TESTS PASSED]")

def test_preferred_criteria_validation():
    intent = {
        "location": "Seoul",
        "activities": [],
        "atmosphere": [],
        "companions": [],
        "preferences": [],
        "preferred_criteria": [],
    }

    # Case 1: No preference
    assert validate_search_intent(intent) == []

    # Case 2: Valid criteria
    intent["preferred_criteria"] = ["rest", "tea_expertise"]
    assert validate_search_intent(intent) == []

    # Case 3: Invalid criterion
    intent["preferred_criteria"] = ["invalid_criterion"]
    assert validate_search_intent(intent)

    # Case 4: Duplicate criteria
    intent["preferred_criteria"] = ["rest", "rest"]
    assert validate_search_intent(intent)

    # Case 5: Invalid data type
    intent["preferred_criteria"] = "rest"
    assert validate_search_intent(intent)

    # Case 6: Missing field
    del intent["preferred_criteria"]
    assert validate_search_intent(intent)

if __name__ == "__main__":
    asyncio.run(main())
