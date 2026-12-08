
from orchestrator_budget import (
    ExecutionBudget,
    BudgetExceededError,
)


def expect_budget_error(action):
    try:
        action()
    except BudgetExceededError:
        return

    raise AssertionError(
        "Expected BudgetExceededError was not raised"
    )


def test_search_budget():
    budget = ExecutionBudget(max_search_calls=2)

    budget.use_search()
    budget.use_search()

    assert budget.search_calls == 2

    expect_budget_error(budget.use_search)

    assert budget.search_calls == 2
    print("[PASS] Search budget enforced")


def test_page_read_budget():
    budget = ExecutionBudget(max_page_reads=1)

    budget.use_page_read()

    expect_budget_error(budget.use_page_read)

    assert budget.page_reads == 1
    print("[PASS] Page read budget enforced")


def test_agent_attempt_budget():
    budget = ExecutionBudget(max_agent_attempts=2)

    budget.use_agent_attempt("search")
    budget.use_agent_attempt("search")

    expect_budget_error(
        lambda: budget.use_agent_attempt("search")
    )

    assert budget.agent_attempts["search"] == 2

    # 다른 Agent의 예산은 독립적으로 관리됩니다.
    budget.use_agent_attempt("evaluation")

    assert budget.agent_attempts["evaluation"] == 1
    print("[PASS] Agent attempt budget enforced")


def test_budget_summary():
    budget = ExecutionBudget(
        max_search_calls=2,
        max_page_reads=1,
        max_agent_attempts=2,
    )

    budget.use_search()
    budget.use_page_read()
    budget.use_agent_attempt("reviewer")

    summary = budget.summary()

    assert summary["search_calls"] == 1
    assert summary["page_reads"] == 1
    assert summary["agent_attempts"]["reviewer"] == 1

    print("[PASS] Budget summary accurate")


def test_invalid_configuration():
    for kwargs in (
        {"max_search_calls": 0},
        {"max_page_reads": -1},
        {"max_agent_attempts": 1.5},
    ):
        try:
            ExecutionBudget(**kwargs)
        except ValueError:
            continue

        raise AssertionError(
            f"Invalid configuration accepted: {kwargs}"
        )

    print("[PASS] Invalid budget configuration rejected")


if __name__ == "__main__":
    test_search_budget()
    test_page_read_budget()
    test_agent_attempt_budget()
    test_budget_summary()
    test_invalid_configuration()

    print("\n[ALL BUDGET TESTS PASSED]")
