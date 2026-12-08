
import asyncio

from orchestrator_budget import BudgetExceededError


class RetryExhaustedError(Exception):
    """허용된 재시도 횟수를 모두 사용한 경우."""
    pass


async def run_with_retry(
    agent,
    input_data,
    stage_name,
    agent_runner,
    budget,
):
    """
    Agent 실행에 실패하면 제한된 횟수만 재시도합니다.

    - 최대 시도 횟수는 ExecutionBudget이 결정합니다.
    - TimeoutError, ConnectionError만 재시도합니다.
    - JSON 파싱 오류나 검증 오류는 재시도하지 않습니다.
    - 예산 초과 시 즉시 중단합니다.
    """

    last_error = None

    for attempt in range(budget.max_agent_attempts):
        budget.use_agent_attempt(stage_name)

        try:
            return await agent_runner(
                agent,
                input_data,
                stage_name,
            )

        except (TimeoutError, ConnectionError) as exc:
            last_error = exc

            if attempt + 1 >= budget.max_agent_attempts:
                break

            # 짧은 대기 후 재시도
            await asyncio.sleep(0.5)

    raise RetryExhaustedError(
        f"{stage_name} failed after "
        f"{budget.max_agent_attempts} attempts: {last_error}"
    )
