
from contextvars import ContextVar
from functools import wraps

from orchestrator_budget import BudgetExceededError


_active_budget = ContextVar(
    "tea_express_active_budget",
    default=None,
)


def activate_tool_budget(budget):
    """현재 실행 흐름에 검색 예산을 연결합니다."""
    return _active_budget.set(budget)


def deactivate_tool_budget(token):
    """이전 실행 흐름의 예산 상태를 복원합니다."""
    _active_budget.reset(token)


def budgeted_search(func):
    """검색 도구 호출 전에 검색 예산을 확인합니다."""

    @wraps(func)
    def wrapper(*args, **kwargs):
        budget = _active_budget.get()

        if budget is not None:
            budget.use_search()

        return func(*args, **kwargs)

    return wrapper


def budgeted_page_read(func):
    """페이지 읽기 전에 예산을 확인합니다."""

    @wraps(func)
    def wrapper(*args, **kwargs):
        budget = _active_budget.get()

        if budget is not None:
            budget.use_page_read()

        return func(*args, **kwargs)

    return wrapper
