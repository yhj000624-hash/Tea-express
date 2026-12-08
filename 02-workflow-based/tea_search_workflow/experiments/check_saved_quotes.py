import asyncio
import json
from datetime import datetime, timezone

# 환경변수를 먼저 로딩합니다.
from .run_collection import BASE_DIR
from . import agent

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.workflow import START, Workflow
from google.genai import types


async def main():
    source = BASE_DIR / "outputs" / "20260919T051346_743154Z"

    original = json.loads(
        (source / "initial_review_results.json").read_text(
            encoding="utf-8"
        )
    )
    matches = [
        candidate
        for candidate in original["candidates"]
        if candidate["name"] == "지대방"
    ]

    if len(matches) != 1:
        raise ValueError("저장 자료에서 지대방 한 곳을 찾을 수 없습니다.")

    candidate = matches[0]
    before_fit = candidate["fit"]
    before_quotes = [
        item["quote"] for item in candidate["evidence"]
    ]

    # 이전 판단을 새 평가의 근거로 사용하지 않도록 제거합니다.
    candidate.pop("assessments", None)
    candidate.pop("fit", None)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    output = BASE_DIR / "outputs" / ("quality_quotes_" + stamp)
    output.mkdir(parents=True, exist_ok=True)

    state = {
        "regions": ["인사동"],
        "max_source_age_days": 365,
        "invalid_quote_policy": "exclude",
        "fit_criteria": json.dumps(
            agent.FIT_CRITERIA, ensure_ascii=False
        ),
        "deduplicated_candidates": json.dumps(
            {"candidates": [candidate]}, ensure_ascii=False
        ),
        "search_results": (
            source / "workflow_search_results.json"
        ).read_text(encoding="utf-8"),
    }

    # 기존 저장 자료만 사용합니다.
    # 검색·추가 조사·후보 선정 단계는 실행하지 않습니다.
    workflow = Workflow(
        name="saved_quotes_check",
        edges=[(
            START,
            agent.prepare_initial_quality_step,
            agent.initial_quality_agent,
            agent.apply_initial_quality_step,
            agent.prepare_initial_assessment_ids_step,
            agent.initial_assessment_agent,
            agent.resolve_initial_assessment_ids_step,
            agent.aggregate_initial_fit_step,
        )],
    )

    service = InMemorySessionService()
    session = await service.create_session(
        app_name="saved_quotes_check",
        user_id="local_user",
        state=state,
    )
    runner = Runner(
        agent=workflow,
        app_name="saved_quotes_check",
        session_service=service,
    )

    print("지대방 한 곳: Gemini 품질 검증·초기 평가 실행")
    print("Tavily·Google Maps API 호출 없음")
    print("결과 폴더:", output)

    updated = None

    try:
        async for event in runner.run_async(
            user_id="local_user",
            session_id=session.id,
            new_message=types.Content(
                role="user",
                parts=[types.Part(
                    text="저장 자료의 관련 인용을 보존하고 평가하세요."
                )],
            ),
        ):
            if event.is_final_response():
                print("단계 응답:", event.author)

    finally:
        updated = await service.get_session(
            app_name="saved_quotes_check",
            user_id="local_user",
            session_id=session.id,
        )

        # 실패하더라도 확보된 출력은 새 폴더에 보존합니다.
        if updated is not None:
            for key in (
                "quality_input",
                "initial_quality_audit",
                "deduplicated_candidates",
                "assessment_id_input",
                "initial_assessment_ids",
                "initial_assessments",
                "initial_review_results",
            ):
                value = updated.state.get(key)
                if value is not None:
                    text = (
                        value if isinstance(value, str)
                        else json.dumps(value, ensure_ascii=False, indent=2)
                    )
                    (output / f"{key}.json").write_text(
                        text, encoding="utf-8"
                    )

    if updated is None:
        raise ValueError("실행 결과 세션이 없습니다.")

    result = json.loads(
        updated.state["initial_review_results"]
    )["candidates"][0]

    # 새 형식이 실제 모델 응답에도 포함됐는지 검사합니다.
    audit = agent.parse_json_output(
        updated.state["initial_quality_audit"]
    )
    if not all(
        isinstance(check.get("evidence_quotes"), list)
        for check in audit["checks"]
    ):
        raise ValueError("모델 출력에 evidence_quotes 목록이 누락됐습니다.")

    after_quotes = [item["quote"] for item in result["evidence"]]
    summary = {
        "candidate_id": result["candidate_id"],
        "name": result["name"],
        "before_fit": before_fit,
        "after_fit": result["fit"],
        "before_quotes": before_quotes,
        "after_quotes": after_quotes,
        "new_quotes": [
            quote for quote in after_quotes
            if quote not in before_quotes
        ],
        "assessments": result["assessments"],
        "quality_flags": result.get("quality_flags", []),
        "rejected_source_count": sum(
            check.get("validation_status") == "rejected"
            for check in result["quality_checks"]
        ),
    }

    summary_path = output / "quality_quotes_summary.json"
    summary_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print("이전 fit:", before_fit)
    print("새 fit:", result["fit"])
    print("이전 인용 수:", len(before_quotes))
    print("새 인용 수:", len(after_quotes))
    print("제외된 자료 수:", summary["rejected_source_count"])

    for assessment in result["assessments"]:
        print(assessment["criterion"], assessment["status"])

    print("완료: 저장 자료 품질 검증·평가")
    print("검토할 파일:", summary_path)


if __name__ == "__main__":
    asyncio.run(main())