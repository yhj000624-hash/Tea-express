"""저장한 두 후보의 자료 검증 -> 재평가 -> 최종 집계. Tavily 호출 없음."""
import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.workflow import START, Workflow
from google.genai import types

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env", override=True)

from . import agent
from .ranking import FIT_CRITERIA


def load_saved_state(source):
    def read(name):
        return json.loads((source / name).read_text(encoding="utf-8"))

    ids = {"place_001", "place_004"}
    candidates = [c for c in read("reassessment_candidates.json")["candidates"]
                  if c["candidate_id"] in ids]
    initial = [c for c in read("review_candidates.json")["candidates"]
               if c["candidate_id"] in ids]
    for group in (candidates, initial):
        if len(group) != 2 or {c["candidate_id"] for c in group} != ids:
            raise ValueError("검사 대상 두 곳의 ID를 확인하세요.")

    return {
        "regions": ["인사동"],
        "max_source_age_days": 365,
        "fit_criteria": json.dumps(FIT_CRITERIA, ensure_ascii=False),
        "search_results": (source / "workflow_search_results.json").read_text(encoding="utf-8"),
        "reassessment_candidates": json.dumps({"candidates": candidates}, ensure_ascii=False),
        "review_candidates": json.dumps({
            "candidates": initial,
            "unselected_candidates": [],
            "selection_method": "saved_two_candidate_test",
            "max_candidates": 2,
        }, ensure_ascii=False),
    }


def save_state(state, output_dir):
    for key in (
        "quality_input", "follow_up_quality_audit",
        "reassessment_candidates", "reassessments", "final_results",
    ):
        value = state.get(key)
        if isinstance(value, str):
            # LLM 응답은 코드 블록을 포함할 수도 있으므로 txt로 원본 보관
            suffix = ".txt" if key in {"follow_up_quality_audit", "reassessments"} else ".json"
            (output_dir / (key + suffix)).write_text(value, encoding="utf-8")


async def run_check(source, output_dir):
    state = load_saved_state(source)
    output_dir.mkdir(parents=True, exist_ok=False)
    (output_dir / "input_state.json").write_text(
        json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    sessions = InMemorySessionService()
    app_name, user_id = "saved_quality_and_reassessment", "local_user"
    session = await sessions.create_session(app_name=app_name, user_id=user_id, state=state)
    workflow = Workflow(name="saved_quality_workflow", edges=[(
        START,
        agent.prepare_follow_up_quality_step,
        agent.follow_up_quality_agent,
        agent.apply_follow_up_quality_step,
        agent.reassessment_agent,
        agent.finalize_results_step,
    )])
    runner = Runner(agent=workflow, app_name=app_name, session_service=sessions)

    updated = None
    failed = False
    try:
        async for event in runner.run_async(
            user_id=user_id, session_id=session.id,
            new_message=types.Content(role="user", parts=[types.Part(
                text="저장 자료를 검증하고, 검증 결과로 재평가한 뒤 최종 집계하세요."
            )]),
        ):
            if event.is_final_response():
                print("단계 응답:", event.author)
    except BaseException:
        failed = True
        raise
    finally:
        try:
            updated = await sessions.get_session(
                app_name=app_name, user_id=user_id, session_id=session.id
            )
            if updated is not None:
                save_state(updated.state, output_dir)
        except Exception:
            if not failed:
                raise
            print("추가 저장 오류가 발생했습니다. 원래 실행 오류를 유지합니다.")
        print("결과 폴더:", output_dir)

    if updated is None or "final_results" not in updated.state:
        raise ValueError("최종 결과가 없습니다. 저장된 단계 응답을 확인하세요.")

    result = json.loads(updated.state["final_results"])
    summary = []
    for candidate in result["candidates"]:
        if not candidate["evidence"] and any(
            a["status"] != "unknown" for a in candidate["assessments"]
        ):
            raise ValueError("근거가 없는 후보에 확정 평가가 생겼습니다.")
        urls = {e["source_url"] for e in candidate["evidence"]}
        summary.append({
            "name": candidate["name"],
            "candidate_id": candidate["candidate_id"],
            "evidence_count": len(candidate["evidence"]),
            "unique_source_url_count": len(urls),
            "fit_before": candidate["fit_before_follow_up"],
            "fit_after": candidate["fit"],
            "quality_flags": candidate["quality_flags"],
            "checks": candidate["quality_checks"],
            "assessments": candidate["assessments"],
        })
        print(candidate["name"], candidate["fit"])

    (output_dir / "quality_reassessment_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("PASS: quality validation and reassessment completed")
    return result


async def main():
    source = BASE_DIR / "outputs" / "20260918T122944_554480Z"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    output_dir = BASE_DIR / "outputs" / f"quality_reassessment_{stamp}"
    print("저장 자료 두 곳 검증 + 재평가: Gemini 단계 2개, Tavily 검색 없음")
    await run_check(source, output_dir)


if __name__ == "__main__":
    asyncio.run(main())
