import asyncio
import json
from copy import deepcopy
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch

# 환경변수를 먼저 로딩
from .run_collection import BASE_DIR
from . import agent
from .ranking import FIT_CRITERIA, merge_initial_assessments

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.workflow import START, Workflow
from google.genai import types


def save_outputs(state, output):
    """모델 원본과 Python 변환 결과를 함께 저장합니다."""
    keys = (
        "assessment_id_input",
        "reassessment_ids",
        "reassessments",
        "follow_up_id_input",
        "follow_up_plan_ids",
        "follow_up_plan",
    )

    for key in keys:
        value = state.get(key)
        if value is None:
            continue

        text = (
            value if isinstance(value, str)
            else json.dumps(value, ensure_ascii=False, indent=2)
        )
        (output / f"{key}.json").write_text(text, encoding="utf-8")


def fake_search(query):
    """실제 Tavily 검색을 하지 않는 테스트 함수."""
    return {
        "query": query,
        "status": "success",
        "results": [],
        "error": None,
    }


def fake_read_page(url):
    """실제 페이지를 조회하지 않는 테스트 함수."""
    return {
        "url": url,
        "status": "success",
        "content": "TEST ONLY",
        "error": None,
    }


async def main():
    source = (
        BASE_DIR / "outputs"
        / "resumed_reassessment_20260918T165324_759722Z"
    )

    state = {
        "regions": ["인사동"],
        "max_candidates": 5,
        "fit_criteria": json.dumps(FIT_CRITERIA, ensure_ascii=False),
        "reassessment_candidates": (
            source / "reassessment_candidates.json"
        ).read_text(encoding="utf-8"),
        "follow_up_targets": (
            source / "follow_up_targets.json"
        ).read_text(encoding="utf-8"),
    }

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    output = BASE_DIR / "outputs" / f"id_check_{stamp}"
    output.mkdir(parents=True, exist_ok=False)

    # 두 ID 출력 계약을 각각 검사합니다.
    # 계획 검사는 저장된 unknown 대상 기준이며 재평가 결과로 다시 선정하지 않습니다.
    workflow = Workflow(
        name="saved_id_check",
        edges=[(
            START,
            agent.prepare_reassessment_ids_step,
            agent.reassessment_agent,
            agent.resolve_reassessment_ids_step,
            agent.prepare_follow_up_ids_step,
            agent.follow_up_plan_agent,
            agent.resolve_follow_up_ids_step,
        )],
    )

    service = InMemorySessionService()
    session = await service.create_session(
        app_name="saved_id_check",
        user_id="local_user",
        state=state,
    )
    runner = Runner(
        agent=workflow,
        app_name="saved_id_check",
        session_service=service,
    )

    print("Gemini 재평가·조사계획 두 단계 실행")
    print("실제 Tavily 검색과 페이지 조회는 실행하지 않습니다.")
    print("결과 폴더:", output)

    try:
        async for event in runner.run_async(
            user_id="local_user",
            session_id=session.id,
            new_message=types.Content(
                role="user",
                parts=[types.Part(
                    text="저장된 자료로 평가와 조사 계획을 ID 형식으로 작성하세요."
                )],
            ),
        ):
            if event.is_final_response():
                print("단계 응답:", event.author)
    finally:
        updated = await service.get_session(
            app_name="saved_id_check",
            user_id="local_user",
            session_id=session.id,
        )
        if updated is not None:
            save_outputs(updated.state, output)

    if updated is None:
        raise ValueError("실행 결과 세션이 없습니다.")

    checked_state = dict(updated.state)

    # 실제 모델 출력이 ID로 복원된 뒤 기존 평가 검사도 통과하는지 확인
    candidates = json.loads(
        checked_state["reassessment_candidates"]
    )["candidates"]
    assessments = agent.parse_json_output(
        checked_state["reassessments"]
    )
    evaluated = merge_initial_assessments(candidates, assessments)

    print("PASS: actual model evidence IDs and assessment validation")

    # 실제 실행 함수의 전체 계획 검사까지 확인하되 API는 가짜로 대체
    test_state = deepcopy(checked_state)
    test_state["follow_up_counts"] = {}
    test_ctx = SimpleNamespace(state=test_state)

    with (
        patch.object(agent, "search_places", side_effect=fake_search) as search,
        patch.object(agent, "read_page", side_effect=fake_read_page) as read,
    ):
        async for _ in agent.execute_follow_up_step._func(test_ctx):
            pass

        fake_call_count = search.call_count + read.call_count

    assert all(
        0 <= count <= agent.MAX_FOLLOW_UPS
        for count in test_state["follow_up_counts"].values()
    )

    print("PASS: actual model plan passed validation with fake tools")

    # 가짜 조사 결과는 실제 final_results에 저장하지 않습니다.
    summary = {
        "test_only": True,
        "real_tavily_calls": 0,
        "fake_tool_calls": fake_call_count,
        "candidate_count": len(evaluated),
        "candidates": [
            {
                "candidate_id": candidate["candidate_id"],
                "name": candidate["name"],
                "fit": candidate["fit"],
                "supported_assessments": [
                    {
                        "criterion": item["criterion"],
                        "evidence_id": item.get("evidence_id"),
                        "evidence": item["evidence"],
                        "source_url": item["source_url"],
                    }
                    for item in candidate["assessments"]
                    if item["status"] == "supported"
                ],
            }
            for candidate in evaluated
        ],
    }

    (output / "id_check_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    for candidate in summary["candidates"]:
        print(candidate["name"], candidate["fit"])

    print("PASS: saved ID checks completed")
    print("확인할 파일:", output / "id_check_summary.json")


if __name__ == "__main__":
    asyncio.run(main())