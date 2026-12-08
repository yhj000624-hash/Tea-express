
from search_validation import validate_search_result
from validation import (
    validate_criteria,
    validate_evaluation_values,
    validate_evidence,
    validate_candidate_identity,
)
from reviewer_validation import validate_review_result


def validate_pipeline_results(search_result, evaluation_result, review_result):
    """세 Agent의 결과 구조와 후보 연결 관계를 검증합니다."""

    errors = []

    # 1. Search Agent
    search_errors = validate_search_result(search_result)
    errors.extend(f"Search: {e}" for e in search_errors)

    if not isinstance(evaluation_result, dict):
        return errors + ["Evaluation: result must be an object"]

    if not isinstance(review_result, dict):
        return errors + ["Reviewer: result must be an object"]

    search_candidates = search_result.get("candidates", []) if isinstance(search_result, dict) else []
    evaluation_candidates = evaluation_result.get("candidates")

    if not isinstance(evaluation_candidates, list):
        return errors + ["Evaluation: candidates must be a list"]

    def identity(candidate):
        return (
            candidate["name"].strip().casefold(),
            candidate["address"].strip().casefold(),
        )

    # 2. Evaluation Agent
    for index, candidate in enumerate(evaluation_candidates):
        candidate_errors = validate_candidate_identity(candidate)
        errors.extend(
            f"Evaluation candidate {index}: {e}"
            for e in candidate_errors
        )

        if candidate_errors:
            continue

        evaluations = candidate.get("evaluations")

        if not isinstance(evaluations, list):
            errors.append(
                f"Evaluation candidate {index}: evaluations must be a list"
            )
            continue

        criteria = [
            item.get("criterion") if isinstance(item, dict) else None
            for item in evaluations
        ]

        errors.extend(validate_criteria(criteria))
        errors.extend(validate_evaluation_values(evaluations))
        errors.extend(validate_evidence(evaluations))

    # 3. Search ↔ Evaluation candidate identity
    if (
        isinstance(search_candidates, list)
        and all(isinstance(c, dict) and "name" in c and "address" in c for c in search_candidates)
        and all(isinstance(c, dict) and "name" in c and "address" in c for c in evaluation_candidates)
    ):
        search_ids = {identity(c) for c in search_candidates}
        evaluation_ids = {identity(c) for c in evaluation_candidates}

        if search_ids != evaluation_ids:
            errors.append(
                "Search/Evaluation candidate identities do not match"
            )

    # 4. Reviewer Agent
    review_items = []

    for candidate in evaluation_candidates:
        if not isinstance(candidate, dict):
            continue

        for evaluation in candidate.get("evaluations", []):
            if not isinstance(evaluation, dict):
                continue

            review_items.append({
                "place_name": candidate.get("name"),
                "criterion": evaluation.get("criterion"),
                "status": evaluation.get("status"),
                "evidence_strength": evaluation.get("evidence_strength"),
                "reason": evaluation.get("reason"),
                "quote": evaluation.get("quote"),
                "source_url": evaluation.get("source_url"),
            })

    errors.extend(
        f"Reviewer: {e}"
        for e in validate_review_result(review_items, review_result)
    )

    return errors
