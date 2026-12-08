import asyncio
import json
import sys
from copy import deepcopy
from datetime import datetime, timezone
from types import SimpleNamespace

# 환경변수를 먼저 읽고 기존 저장 함수를 가져옵니다.
from .run_collection import BASE_DIR, save_stage_outputs
from . import agent

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.workflow import START, Workflow
from google.genai import types


async def main():
    source = (
        BASE_DIR / "outputs"
        / "resumed_follow_up_20260918T164124_155640Z"
    )

    state = {
        "regions": ["인사동"],
        "queries_per_segment": 1,
        "max_candidates": 5,
        "max_source_age_days": 365,
        "invalid_quote_policy": "exclude",
        "fit_criteria": json.dumps(
            agent.FIT_CRITERIA, ensure_ascii=False
        ),
    }

    filenames = {
        "generated_queries": "query_response.txt",
        "search_results": "workflow_search_results.json",
        "extracted_candidates": "candidate_response.txt",
        "deduplicated_candidates": "deduplicated_candidates.json",
        "initial_quality_audit": "initial_quality_audit.json",
        "initial_assessments": "initial_assessments.json",
        "initial_review_results": "initial_review_results.json",
        "review_candidates": "review_candidates.json",
        "follow_up_targets": "follow_up_targets.json",
        "follow_up_plan": "follow_up_plan.json",
        "follow_up_results": "follow_up_results.json",
        "reassessment_candidates": "reassessment_candidates.json",
        "follow_up_quality_audit": "follow_up_quality_audit.json",
    }

    for key, filename in filenames.items():
        state[key] = (source / filename).read_text(encoding="utf-8")

    # 저장된 추가 조사 자료로부터 검증 입력을 재구성
    ctx = SimpleNamespace(state=state)
    state["quality_input"] = json.dumps(
        agent.build_quality_input(ctx, "reassessment_candidates"),
        ensure_ascii=False,
    )

    # API 없이 검증하고, 부정절한 인용이 포함된 자료를 제외
    agent.apply_quality_checks(
        ctx,
        input_key="reassessment_candidates",
        output_key="reassessment_candidates",
        audit_key="follow_up_quality_audit",
    )

    checked = json.loads(state["reassessment_candidates"])
    rejected_count = 0

    for candidate in checked["candidates"]:
        rejected = [
            check
            for check in candidate["quality_checks"]
            if check.get("validation_status") == "rejected"
        ]
        rejected_count += len(rejected)
        print(
            candidate["name"],
            "사용 가능한 근거:", len(candidate["evidence"]),
            "제외한 자료:", len(rejected),
        )

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    output = BASE_DIR / "outputs" / ("resumed_reassessment_" + stamp)
    save_stage_outputs(state, output)

    print("PASS: quality validation completed")
    print("인용 오류로 제외한 자료:", rejected_count)
    print("저장 폴더:", output)

    if "--run" not in sys.argv:
        return


    # 검색·후보 추출·초기 품질 검증을 건너뛰고 이어갑니다.
    workflow = Workflow(
        name="tea_search_workflow",
        edges=[(
            START,
            agent.prepare_reassessment_ids_step,
            agent.reassessment_agent,
            agent.resolve_reassessment_ids_step,
            agent.finalize_results_step,
            agent.attach_visit_info_step,
        )],
    )

    service = InMemorySessionService()
    session = await service.create_session(
        app_name="tea_search_workflow",
        user_id="local_user",
        state=state,
    )
    runner = Runner(
        agent=workflow,
        app_name="tea_search_workflow",
        session_service=service,
    )

    print("재평가부터 재개합니다. Tavily 호출 없이 Gemini 재평가만 실행합니다.")
    try:
        async for event in runner.run_async(
            user_id="local_user",
            session_id=session.id,
            new_message=types.Content(
                role="user",
                parts=[types.Part(
                    text="저장된 검증 결과를 사용해 남은 단계를 수행하세요."
                )],
            ),
        ):
            if event.is_final_response():
                print("단계 응답:", event.author)
    finally:
        updated = await service.get_session(
            app_name="tea_search_workflow",
            user_id="local_user",
            session_id=session.id,
        )
        if updated is not None:
            save_stage_outputs(updated.state, output)

    if updated is None:
        raise ValueError("실행 결과 세션이 없습니다.")

    final = json.loads(updated.state["final_results"])
    if any("visit_info" not in item for item in final["candidates"]):
        raise ValueError("방문 정보 보완이 완료되지 않았습니다.")

    print("완료: 최종 후보", len(final["candidates"]), "곳")
    print("결과 폴더:", output)


if __name__ == "__main__":
    asyncio.run(main())