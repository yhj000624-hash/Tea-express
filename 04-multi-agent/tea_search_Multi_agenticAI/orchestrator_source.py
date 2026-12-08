
import copy

from tools import verify_source_quote


def attach_source_verification(evaluation_result):
    """수집된 출처를 기준으로 인용문 검증 상태를 추가합니다."""

    result = copy.deepcopy(evaluation_result)

    if not isinstance(result, dict):
        raise ValueError("evaluation_result must be an object")

    candidates = result.get("candidates")

    if not isinstance(candidates, list):
        raise ValueError("candidates must be a list")

    for candidate in candidates:
        evaluations = candidate.get("evaluations", [])

        for evaluation in evaluations:
            quote = evaluation.get("quote")
            source_url = evaluation.get("source_url")

            if quote is None and source_url is None:
                evaluation["source_verification_status"] = "no_evidence"
                continue

            verification = verify_source_quote(
                source_url,
                quote,
            )

            evaluation["source_verification_status"] = (
                verification["source_verification_status"]
            )

    return result
