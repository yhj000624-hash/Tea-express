
from dataclasses import dataclass, field


class BudgetExceededError(Exception):
    """허용된 실행 예산을 초과한 경우 발생합니다."""
    pass


@dataclass
class ExecutionBudget:
    max_search_calls: int = 6
    max_page_reads: int = 6
    max_agent_attempts: int = 2

    search_calls: int = 0
    page_reads: int = 0

    agent_attempts: dict = field(default_factory=dict)

    def __post_init__(self):
        for name in (
            "max_search_calls",
            "max_page_reads",
            "max_agent_attempts",
        ):
            value = getattr(self, name)

            if type(value) is not int or value < 1:
                raise ValueError(
                    f"{name} must be a positive integer"
                )

    def use_search(self):
        if self.search_calls >= self.max_search_calls:
            raise BudgetExceededError(
                "Search call budget exceeded"
            )

        self.search_calls += 1

    def use_page_read(self):
        if self.page_reads >= self.max_page_reads:
            raise BudgetExceededError(
                "Page read budget exceeded"
            )

        self.page_reads += 1

    def use_agent_attempt(self, stage_name):
        attempts = self.agent_attempts.get(stage_name, 0)

        if attempts >= self.max_agent_attempts:
            raise BudgetExceededError(
                f"{stage_name} attempt budget exceeded"
            )

        self.agent_attempts[stage_name] = attempts + 1

    def summary(self):
        return {
            "search_calls": self.search_calls,
            "max_search_calls": self.max_search_calls,
            "page_reads": self.page_reads,
            "max_page_reads": self.max_page_reads,
            "agent_attempts": dict(self.agent_attempts),
            "max_agent_attempts": self.max_agent_attempts,
        }
