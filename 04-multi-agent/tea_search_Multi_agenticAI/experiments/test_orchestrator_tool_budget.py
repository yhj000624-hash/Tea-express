
from orchestrator_budget import (
    ExecutionBudget,
    BudgetExceededError,
)

from orchestrator_tool_budget import (
    activate_tool_budget,
    deactivate_tool_budget,
    budgeted_search,
    budgeted_page_read,
)


SEARCH_CALLS = []
PAGE_CALLS = []


@budgeted_search
def fake_search(query):
    SEARCH_CALLS.append(query)
    return {"results": [query]}


@budgeted_page_read
def fake_page_read(url):
    PAGE_CALLS.append(url)
    return {"content": url}


def test_search_budget():
    SEARCH_CALLS.clear()

    budget = ExecutionBudget(
        max_search_calls=6,
        max_page_reads=6,
    )

    token = activate_tool_budget(budget)

    try:
        for i in range(6):
            fake_search(f"tea query {i}")

        assert len(SEARCH_CALLS) == 6
        assert budget.search_calls == 6

        try:
            fake_search("seventh query")
        except BudgetExceededError:
            pass
        else:
            raise AssertionError(
                "Seventh search should be blocked"
            )

        assert len(SEARCH_CALLS) == 6
        assert budget.search_calls == 6

        print("[PASS] Search budget enforced")

    finally:
        deactivate_tool_budget(token)


def test_page_read_budget():
    PAGE_CALLS.clear()

    budget = ExecutionBudget(
        max_search_calls=6,
        max_page_reads=6,
    )

    token = activate_tool_budget(budget)

    try:
        for i in range(6):
            fake_page_read(f"https://example.com/{i}")

        assert len(PAGE_CALLS) == 6
        assert budget.page_reads == 6

        try:
            fake_page_read("https://example.com/seventh")
        except BudgetExceededError:
            pass
        else:
            raise AssertionError(
                "Seventh page read should be blocked"
            )

        assert len(PAGE_CALLS) == 6
        assert budget.page_reads == 6

        print("[PASS] Page read budget enforced")

    finally:
        deactivate_tool_budget(token)


def test_budget_isolation():
    SEARCH_CALLS.clear()

    first_budget = ExecutionBudget(max_search_calls=1)
    second_budget = ExecutionBudget(max_search_calls=1)

    token1 = activate_tool_budget(first_budget)

    try:
        fake_search("first pipeline")

        token2 = activate_tool_budget(second_budget)

        try:
            fake_search("second pipeline")
        finally:
            deactivate_tool_budget(token2)

        assert first_budget.search_calls == 1
        assert second_budget.search_calls == 1

        print("[PASS] Pipeline budgets isolated")

    finally:
        deactivate_tool_budget(token1)


def test_budget_deactivation():
    SEARCH_CALLS.clear()

    budget = ExecutionBudget(max_search_calls=1)

    token = activate_tool_budget(budget)

    try:
        fake_search("within budget")
    finally:
        deactivate_tool_budget(token)

    fake_search("outside budget")

    assert budget.search_calls == 1
    assert len(SEARCH_CALLS) == 2

    print("[PASS] Budget context restored")


if __name__ == "__main__":
    test_search_budget()
    test_page_read_budget()
    test_budget_isolation()
    test_budget_deactivation()

    print("\n[ALL TOOL BUDGET TESTS PASSED]")
