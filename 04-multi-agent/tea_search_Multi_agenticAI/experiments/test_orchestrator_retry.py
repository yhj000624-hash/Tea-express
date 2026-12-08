
import asyncio
from unittest.mock import patch

from orchestrator_budget import (
    ExecutionBudget,
    BudgetExceededError,
)
from orchestrator_retry import (
    run_with_retry,
    RetryExhaustedError,
)


async def test_success_first_attempt():
    calls = []

    async def fake_runner(agent, input_data, stage_name):
        calls.append(stage_name)
        return {"status": "success"}

    budget = ExecutionBudget(max_agent_attempts=2)

    result = await run_with_retry(
        None, {}, "search", fake_runner, budget
    )

    assert result["status"] == "success"
    assert len(calls) == 1
    assert budget.agent_attempts["search"] == 1

    print("[PASS] First attempt success")


async def test_success_after_retry():
    calls = []

    async def fake_runner(agent, input_data, stage_name):
        calls.append(stage_name)

        if len(calls) == 1:
            raise TimeoutError("Temporary timeout")

        return {"status": "success"}

    budget = ExecutionBudget(max_agent_attempts=2)

    with patch(
        "orchestrator_retry.asyncio.sleep",
        new_callable=lambda: fake_sleep,
    ):
        result = await run_with_retry(
            None, {}, "search", fake_runner, budget
        )

    assert result["status"] == "success"
    assert len(calls) == 2
    assert budget.agent_attempts["search"] == 2

    print("[PASS] Temporary failure retried successfully")


async def test_retry_exhaustion():
    calls = []

    async def fake_runner(agent, input_data, stage_name):
        calls.append(stage_name)
        raise ConnectionError("Network unavailable")

    budget = ExecutionBudget(max_agent_attempts=2)

    try:
        with patch(
            "orchestrator_retry.asyncio.sleep",
            new=fake_sleep,
        ):
            await run_with_retry(
                None, {}, "search", fake_runner, budget
            )
    except RetryExhaustedError:
        pass
    else:
        raise AssertionError(
            "Expected RetryExhaustedError"
        )

    assert len(calls) == 2
    assert budget.agent_attempts["search"] == 2

    print("[PASS] Retry limit enforced")


async def test_non_retryable_error():
    calls = []

    async def fake_runner(agent, input_data, stage_name):
        calls.append(stage_name)
        raise ValueError("Invalid JSON")

    budget = ExecutionBudget(max_agent_attempts=2)

    try:
        await run_with_retry(
            None, {}, "evaluation", fake_runner, budget
        )
    except ValueError:
        pass
    else:
        raise AssertionError("Expected ValueError")

    assert len(calls) == 1
    assert budget.agent_attempts["evaluation"] == 1

    print("[PASS] Non-retryable error stops immediately")


async def test_exhausted_budget():
    calls = []

    async def fake_runner(agent, input_data, stage_name):
        calls.append(stage_name)
        return {"status": "success"}

    budget = ExecutionBudget(max_agent_attempts=1)
    budget.use_agent_attempt("search")

    try:
        await run_with_retry(
            None, {}, "search", fake_runner, budget
        )
    except BudgetExceededError:
        pass
    else:
        raise AssertionError(
            "Expected BudgetExceededError"
        )

    assert calls == []

    print("[PASS] Exhausted budget blocks execution")


async def fake_sleep(seconds):
    pass


async def main():
    await test_success_first_attempt()
    await test_success_after_retry()
    await test_retry_exhaustion()
    await test_non_retryable_error()
    await test_exhausted_budget()

    print("\n[ALL RETRY TESTS PASSED]")


if __name__ == "__main__":
    asyncio.run(main())
