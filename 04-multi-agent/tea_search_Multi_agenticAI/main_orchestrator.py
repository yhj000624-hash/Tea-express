
import json
import re
from uuid import uuid4

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from orchestrator_budget import ExecutionBudget, BudgetExceededError
from orchestrator_retry import run_with_retry, RetryExhaustedError

from orchestrator_tool_budget import (
    activate_tool_budget,
    deactivate_tool_budget,
)

from intent_agent import intent_agent
from intent_analysis import validate_search_intent

def parse_agent_json(text):
    """Agent의 JSON 응답을 파싱합니다."""

    if not isinstance(text, str) or not text.strip():
        raise ValueError("Agent returned an empty response")

    cleaned = re.sub(
        r"^```(?:json)?\s*|\s*```$",
        "",
        text.strip(),
        flags=re.IGNORECASE,
    ).strip()

    result = json.loads(cleaned)

    if not isinstance(result, dict):
        raise ValueError("Agent output must be a JSON object")

    return result


async def run_agent(agent, input_data, stage_name):
    """Google ADK Agent 하나를 독립 세션에서 실행합니다."""

    app_name = "tea_express_orchestrator"
    user_id = "orchestrator_user"
    session_id = f"{stage_name}_{uuid4().hex}"

    session_service = InMemorySessionService()

    await session_service.create_session(
        app_name=app_name,
        user_id=user_id,
        session_id=session_id,
    )

    runner = Runner(
        agent=agent,
        app_name=app_name,
        session_service=session_service,
    )

    message = types.Content(
        role="user",
        parts=[
            types.Part(
                text=json.dumps(
                    input_data,
                    ensure_ascii=False,
                    indent=2,
                )
            )
        ],
    )

    final_text = None

    async for event in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=message,
    ):
        if event.is_final_response():
            if event.content and event.content.parts:
                final_text = "".join(
                    part.text
                    for part in event.content.parts
                    if part.text
                )

    if not final_text:
        raise RuntimeError(
            f"{stage_name} did not return a final response"
        )

    return parse_agent_json(final_text)


def validate_evaluation_result(evaluation_result):
    """Evaluation Agent의 출력 구조를 검증합니다."""

    from validation import (
        validate_candidate_identity,
        validate_criteria,
        validate_evaluation_values,
        validate_evidence,
    )

    errors = []

    if not isinstance(evaluation_result, dict):
        return ["Evaluation result must be an object"]

    candidates = evaluation_result.get("candidates")

    if not isinstance(candidates, list):
        return ["Evaluation candidates must be a list"]

    for index, candidate in enumerate(candidates):
        if not isinstance(candidate, dict):
            errors.append(
                f"Candidate {index} must be an object"
            )
            continue

        identity_errors = validate_candidate_identity(candidate)

        errors.extend(
            f"Candidate {index}: {error}"
            for error in identity_errors
        )

        evaluations = candidate.get("evaluations")

        if not isinstance(evaluations, list):
            errors.append(
                f"Candidate {index}: evaluations must be a list"
            )
            continue

        if not all(isinstance(item, dict) for item in evaluations):
            errors.append(
                f"Candidate {index}: invalid evaluation item"
            )
            continue

        criteria = [
            item.get("criterion")
            for item in evaluations
        ]

        errors.extend(
            f"Candidate {index}: {error}"
            for error in validate_criteria(criteria)
        )

        errors.extend(
            f"Candidate {index}: {error}"
            for error in validate_evaluation_values(evaluations)
        )

        errors.extend(
            f"Candidate {index}: {error}"
            for error in validate_evidence(evaluations)
        )

    return errors


async def _run_pipeline(
    user_request,
    agent_runner=run_agent,
    budget=None,
):
    """세 Agent를 순서대로 실행하고 결과를 검증합니다."""

    from search_agent import search_agent
    from evaluation_agent import evaluation_agent
    from reviewer_agent import reviewer_agent

    from search_validation import validate_search_result
    from orchestrator_validation import validate_pipeline_results
    from orchestrator_source import attach_source_verification
    from orchestrator_decision import decide_candidate

    if not isinstance(user_request, str) or not user_request.strip():
        raise ValueError("user_request must be a non-empty string")

    # Execution Budget
    if budget is None:
        budget = ExecutionBudget()

    # Agent 실행 + Retry + Budget 관리
    async def run_with_budget(agent, input_data, stage_name):
        try:
            return await run_with_retry(
                agent=agent,
                input_data=input_data,
                stage_name=stage_name,
                agent_runner=agent_runner,
                budget=budget,
            )

        except BudgetExceededError as exc:
            return {
                "_budget_error": str(exc),
                "_budget_stage": stage_name,
            }

        except RetryExhaustedError as exc:
            return {
                "_retry_error": str(exc),
                "_retry_stage": stage_name,
            }

    # Agent 실행 오류를 공통 형식으로 변환
    def get_execution_error(result, stage_name):
        if "_budget_error" in result:
            return {
                "status": "error",
                "stage": "budget",
                "agent": stage_name,
                "errors": [result["_budget_error"]],
            }

        if "_retry_error" in result:
            return {
                "status": "error",
                "stage": "retry",
                "agent": stage_name,
                "errors": [result["_retry_error"]],
            }

        return None


    # 0. Intent Analysis Agent
    intent_result = await run_with_budget(
        intent_agent,
        {"user_request": user_request},
        "intent",
    )

    execution_error = get_execution_error(
        intent_result,
        "intent",
    )

    if execution_error:
        return execution_error

    intent_errors = validate_search_intent(intent_result)

    if intent_errors:
        return {
            "status": "error",
            "stage": "intent",
            "errors": intent_errors,
        }
    
    # 1. Search Agent
    search_result = await run_with_budget(
        search_agent,
        {
            "user_request": user_request,
            "search_intent": intent_result,
        },
        "search",
    )

    execution_error = get_execution_error(
        search_result,
        "search",
    )

    if execution_error:
        return execution_error

    search_errors = validate_search_result(search_result)

    if search_errors:
        return {
            "status": "error",
            "stage": "search",
            "errors": search_errors,
        }

    # 2. Evaluation Agent
    evaluation_result = await run_with_budget(
        evaluation_agent,
        search_result,
        "evaluation",
    )

    execution_error = get_execution_error(
        evaluation_result,
        "evaluation",
    )

    if execution_error:
        return execution_error

    # 3. Evaluation Validation
    evaluation_errors = validate_evaluation_result(
        evaluation_result
    )

    if evaluation_errors:
        return {
            "status": "error",
            "stage": "evaluation",
            "errors": evaluation_errors,
        }

    # 4. Source Verification
    verified_evaluation = attach_source_verification(
        evaluation_result
    )

    # 5. Reviewer Agent
    review_result = await run_with_budget(
        reviewer_agent,
        verified_evaluation,
        "reviewer",
    )

    execution_error = get_execution_error(
        review_result,
        "reviewer",
    )

    if execution_error:
        return execution_error

    # 6. Pipeline Validation
    errors = validate_pipeline_results(
        search_result,
        verified_evaluation,
        review_result,
    )

    if errors:
        return {
            "status": "error",
            "stage": "validation",
            "errors": errors,
        }

    # 7. Final Decision
    candidates = []

    for candidate in verified_evaluation["candidates"]:
        candidate_reviews = [
            review
            for review in review_result["reviews"]
            if review["place_name"] == candidate["name"]
        ]

        decision = decide_candidate(
            candidate,
            candidate_reviews,
            required_criteria=set(),
        )

        candidates.append(decision)

    if not candidates:
        status = "error"
    elif any(
        candidate["recommendation_status"] != "eligible"
        for candidate in candidates
    ):
        status = "partial"
    else:
        status = "success"

    return {
        "status": status,
        "user_request": user_request,
        "candidates": candidates,
        "errors": [],
    }


async def run_pipeline(
    user_request,
    agent_runner=run_agent,
):
    """검색 예산을 활성화하고 전체 파이프라인을 실행합니다."""

    budget = ExecutionBudget()
    token = activate_tool_budget(budget)

    try:
        return await _run_pipeline(
            user_request,
            agent_runner=agent_runner,
            budget=budget,
        )
    finally:
        deactivate_tool_budget(token)
