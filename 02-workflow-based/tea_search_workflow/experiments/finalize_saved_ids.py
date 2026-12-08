import json
from datetime import datetime, timezone
from types import SimpleNamespace

from .run_collection import BASE_DIR, save_stage_outputs
from . import agent


def main():
    # 실제 모델의 ID 출력 검사를 통과한 최신 결과
    id_folder = (
        BASE_DIR / "outputs"
        / "id_check_20260919T032527_195427Z"
    )

    # 위 ID 검사에 사용했던 원래 후보 자료
    source_folder = (
        BASE_DIR / "outputs"
        / "resumed_reassessment_20260918T165324_759722Z"
    )

    state = {
        "max_source_age_days": 365,
        "review_candidates": (
            source_folder / "review_candidates.json"
        ).read_text(encoding="utf-8"),
        "reassessment_candidates": (
            source_folder / "reassessment_candidates.json"
        ).read_text(encoding="utf-8"),
        "search_results": (
            source_folder / "workflow_search_results.json"
        ).read_text(encoding="utf-8"),

        # 기존 모델 응답 대신, ID 연결 검사를 통과한 최신 평가 사용
        "reassessments": (
            id_folder / "reassessments.json"
        ).read_text(encoding="utf-8"),
    }

    ctx = SimpleNamespace(state=state)

    # Python 함수만 실행합니다. Gemini·Tavily 호출 없음.
    agent.finalize_results_step._func(ctx)
    agent.attach_visit_info_step._func(ctx)

    final = json.loads(state["final_results"])

    # 이번 결과가 어떤 자료로 만들어졌는지 기록
    final["finalization_provenance"] = {
        "candidate_source": source_folder.name,
        "assessment_source": id_folder.name,
        "method": "offline_finalization",
    }

    candidates = final["candidates"]
    ids = [candidate["candidate_id"] for candidate in candidates]

    if len(ids) != len(set(ids)):
        raise ValueError("최종 후보 ID가 중복됐습니다.")

    if len(candidates) > final["max_candidates"]:
        raise ValueError("최종 후보 수가 제한을 초과했습니다.")

    for candidate in candidates:
        if len(candidate["assessments"]) != 8:
            raise ValueError("평가 항목이 8개가 아닙니다.")

        if sum(candidate["fit"].values()) != 8:
            raise ValueError("fit 집계가 평가 항목 수와 다릅니다.")

        visit_info = candidate.get("visit_info")
        if not isinstance(visit_info, dict):
            raise ValueError("방문 정보가 없습니다.")

        if visit_info["map_search"]["kind"] != "search":
            raise ValueError("지도 검색 링크 형식이 다릅니다.")

    state["final_results"] = json.dumps(
        final, ensure_ascii=False, indent=2
    )

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    output = BASE_DIR / "outputs" / f"final_from_ids_{stamp}"
    save_stage_outputs(state, output)

    summary = {
        "api_calls_in_this_script": 0,
        "candidate_count": len(candidates),
        "candidates": [
            {
                "rank": index,
                "candidate_id": candidate["candidate_id"],
                "name": candidate["name"],
                "fit": candidate["fit"],
                "collection_status": candidate["collection_status"],
                "opening_hours": candidate["visit_info"]["opening_hours"],
                "map_search_url": candidate["visit_info"]["map_search"]["url"],
            }
            for index, candidate in enumerate(candidates, start=1)
        ],
    }

    (output / "final_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    for candidate in summary["candidates"]:
        print(candidate["rank"], candidate["name"], candidate["fit"])

    print("PASS: latest ID assessments finalized without API calls")
    print("최종 파일:", output / "final_results.json")
    print("요약 파일:", output / "final_summary.json")


if __name__ == "__main__":
    main()