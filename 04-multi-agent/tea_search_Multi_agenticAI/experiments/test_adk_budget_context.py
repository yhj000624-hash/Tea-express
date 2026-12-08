import asyncio

from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from orchestrator_budget import BudgetExceededError, BudgetExceededError, ExecutionBudget
from orchestrator_tool_budget import (
    activate_tool_budget,
    deactivate_tool_budget,
    budgeted_search,
)
import os
from pathlib import Path
from dotenv import load_dotenv

# 현재 폴더와 상위 폴더에서 .env 파일 찾기
current_dir = Path(__file__).resolve().parent

for env_path in [
    current_dir / ".env",
    current_dir.parent / ".env",
]:
    if env_path.is_file():
        load_dotenv(env_path)
        print(f"[ENV LOADED] {env_path}")
        break

if not (os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")):
    raise RuntimeError(
        "Gemini API key not found. Check your .env file."
    )


CALLS = []


@budgeted_search
def check_budget_context(query: str) -> dict:
    """Check whether the shared search budget is active."""
    CALLS.append(query)
    return {
        "status": "success",
        "query": query,
        "message": "Budget context reached the ADK tool.",
    }

async def main():
    agent = LlmAgent(
        name="budget_context_test_agent",
        model="gemini-3.6-flash",
        instruction=(
            "Call check_budget_context exactly once "
            "with query='test'. "
            "Then briefly report the tool result."
        ),
        tools=[check_budget_context],
    )

    session_service = InMemorySessionService()

    await session_service.create_session(
        app_name="budget_context_test",
        user_id="test_user",
        session_id="test_session",
    )

    runner = Runner(
        agent=agent,
        app_name="budget_context_test",
        session_service=session_service,
    )

    # 1. 검색 예산 설정
    budget = ExecutionBudget(
        max_search_calls=1,
        max_page_reads=1,
        max_agent_attempts=1,
    )

    # 2. 검색 예산을 미리 소진시킴
    budget.search_calls = 1

    # 3. ADK 실행 환경에 예산 연결
    token = activate_tool_budget(budget)

    try:
        message = types.Content(
            role="user",
            parts=[
                types.Part(
                    text="Call the tool once with query='test'."
                )
            ],
        )

        budget_error_detected = False

        # 4. 실제 ADK 실행
        try:
            async for event in runner.run_async(
                user_id="test_user",
                session_id="test_session",
                new_message=message,
            ):
                if event.is_final_response():
                    print("[ADK FINAL RESPONSE]", event.content)

        except BudgetExceededError as exc:
            budget_error_detected = True
            print("[BUDGET ERROR]", str(exc))

        # 5. 실행 결과 확인
        print("[TOOL CALLS]", CALLS)
        print("[BUDGET SUMMARY]", budget.summary())

        # 6. 검증
        assert budget_error_detected, (
            "Expected BudgetExceededError was not raised."
        )

        assert len(CALLS) == 0, (
            "Tool body should not execute after budget exhaustion."
        )

        assert budget.search_calls == 1, (
            "Search call count should not exceed the limit."
        )

        print("[PASS] ADK budget exceeded test")

    finally:
        # 7. 실행 후 ContextVar 정리
        deactivate_tool_budget(token)


if __name__ == "__main__":
    asyncio.run(main())
