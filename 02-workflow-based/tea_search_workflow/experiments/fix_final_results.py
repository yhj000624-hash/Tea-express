import json
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

from .ranking import (
    summarize_fit,
    rank_review_candidates,
    attach_evidence_currentness,
)


def main():
    source = (
        Path(__file__).resolve().parent
        / "outputs"
        / "resumed_reassessment_20260918T165324_759722Z"
        / "finalized_offline_20260918T165700_662385Z"
        / "final_results.json"
    )

    original = json.loads(source.read_text(encoding="utf-8"))
    result = deepcopy(original)

    reasons = {
        ("place_002", "conversation_company"): (
            "한옥 건물이라는 설명만으로 대화·동행 적합성을 "
            "직접 뒷받침할 수 없어 unknown으로 수정"
        ),
        ("place_001", "rest"): (
            "갤러리 겸 찻집이라는 설명과 운영자의 차 공부 이력만으로 "
            "휴식 적합성을 직접 뒷받침할 수 없어 unknown으로 수정"
        ),
    }

    changes = []
    found = set()
    corrected_at = datetime.now(timezone.utc).isoformat()

    for candidate in result["candidates"]:
        # 앞선 복구 과정에서 깨진 사유만 수정합니다.
        for issue in candidate.get("assessment_validation_issues", []):
            reason = issue.get("reason")
            if isinstance(reason, str) and "??" in reason:
                issue["reason_before_encoding_fix"] = reason
                issue["reason"] = (
                    "허용된 평가용 근거에서 인용문을 확인하지 못함"
                )

        for assessment in candidate["assessments"]:
            key = (candidate["candidate_id"], assessment["criterion"])
            if key not in reasons:
                continue

            if key in found:
                raise ValueError(f"평가 항목 중복: {key}")
            found.add(key)

            if assessment["status"] != "supported":
                raise ValueError(f"예상한 supported 상태와 다릅니다: {key}")

            change = {
                "candidate_id": candidate["candidate_id"],
                "before": deepcopy(assessment),
                "reason": reasons[key],
                "corrected_at": corrected_at,
            }

            assessment["status"] = "unknown"
            assessment["evidence"] = None
            assessment["source_url"] = None

            candidate.setdefault(
                "assessment_validation_issues", []
            ).append(deepcopy(change))
            changes.append(change)

        candidate["fit"] = summarize_fit([
            item["status"] for item in candidate["assessments"]
        ])

    if found != set(reasons):
        raise ValueError("수정 대상 평가를 모두 찾지 못했습니다.")

    result["ranking_before_manual_correction"] = [
        candidate["candidate_id"]
        for candidate in original["candidates"]
    ]

    result["candidates"] = rank_review_candidates([
        attach_evidence_currentness(candidate)
        for candidate in result["candidates"]
    ])

    result["ranking_after_follow_up"] = [
        candidate["candidate_id"]
        for candidate in result["candidates"]
    ]
    result["manual_corrections"] = changes

    # 방문 정보와 수집 상태가 유지됐는지 확인
    before_by_id = {
        candidate["candidate_id"]: candidate
        for candidate in original["candidates"]
    }

    for candidate in result["candidates"]:
        before = before_by_id[candidate["candidate_id"]]
        assert candidate["visit_info"] == before["visit_info"]
        assert candidate["collection_status"] == before["collection_status"]
        assert sum(candidate["fit"].values()) == 8

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    output = source.parent / f"corrected_{stamp}"
    output.mkdir(parents=True, exist_ok=False)

    path = output / "final_results.json"
    path.write_text(
        json.dumps(result, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    for candidate in result["candidates"]:
        print(candidate["name"], candidate["fit"])

    print("PASS: two assessments corrected; original preserved")
    print(path)


if __name__ == "__main__":
    main()