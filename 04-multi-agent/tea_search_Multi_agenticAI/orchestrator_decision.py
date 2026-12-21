
def decide_candidate(candidate, reviews, required_criteria=None):
    """Reviewer 결과에 따라 후보의 임시 추천 상태를 결정합니다.

    실제 웹 출처 검증과 영어 지원 조건은 아직 포함하지 않습니다.
    """

    if required_criteria is None:
        required_criteria = set()
    else:
        required_criteria = set(required_criteria)

    evaluations = candidate.get("evaluations", [])

    review_map = {
        review["criterion"]: review
        for review in reviews
        if review.get("place_name") == candidate.get("name")
    }

    issues = []
    reviewed_evaluations = []

    for evaluation in evaluations:
        criterion = evaluation["criterion"]
        review = review_map.get(criterion)

        review_status = (
            review.get("review_status")
            if review is not None
            else "uncertain"
        )

        source_status = evaluation.get(
            "source_verification_status",
            "not_checked",
        )

        evaluation_status = evaluation["status"]

        if evaluation_status in ("supported", "contradicted"):
            if review_status == "pass" and source_status == "verified":
                effective_status = evaluation_status
            else:
                effective_status = "unknown"
        else:
            effective_status = evaluation_status

        reviewed_evaluations.append({
            **evaluation,
            "review_status": review_status,
            "source_verification_status": source_status,
            "effective_status": effective_status,
        })

        if review_status == "fail":
            issues.append(
                f"{criterion}: Reviewer rejected the evaluation"
            )
        elif review_status == "uncertain":
            issues.append(
                f"{criterion}: Reviewer could not confirm the evaluation"
            )

    required_failed = any(
        item["criterion"] in required_criteria
        and (
            item["review_status"] == "fail"
            or item["effective_status"] == "contradicted"
        )
        for item in reviewed_evaluations
    )

    required_unresolved = any(
        item["criterion"] in required_criteria
        and item["effective_status"] == "unknown"
        for item in reviewed_evaluations
    )

    has_mismatch = any(
    item["source_verification_status"] == "mismatch"
    for item in reviewed_evaluations
    )

    all_unknown = all(
    item["effective_status"] == "unknown"
    for item in reviewed_evaluations
    )

    
    if required_failed:
        recommendation_status = "excluded"
    elif required_unresolved or issues or has_mismatch or all_unknown:
        recommendation_status = "unresolved"
    else:
        recommendation_status = "eligible"

    return {
        "name": candidate.get("name"),
        "address": candidate.get("address"),
        "evaluations": reviewed_evaluations,
        "recommendation_status": recommendation_status,
        "issues": issues,
    }
