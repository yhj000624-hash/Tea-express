CRITERIA = [
    "tea_walk",
    "tea_exhibition_craft",
    "rest",
    "conversation_company",
    "korean_tea_learning",
    "korean_tea_experience",
    "tea_expertise",
    "guided_tasting",
]


def calculate_weights(preferred_criteria=None):
    """사용자가 중요하게 생각하는 평가 기준에 가중치를 부여합니다."""

    preferred_criteria = set(preferred_criteria or [])

    unknown = preferred_criteria - set(CRITERIA)
    if unknown:
        raise ValueError(
            f"Unknown ranking criteria: {sorted(unknown)}"
        )

    weights = {
        criterion: (
            3.0 if criterion in preferred_criteria else 1.0
        )
        for criterion in CRITERIA
    }

    total = sum(weights.values())

    return {
        criterion: weight / total
        for criterion, weight in weights.items()
    }


def calculate_candidate_score(candidate, weights):
    """검증된 평가 상태만 사용하여 후보 점수를 계산합니다."""

    evaluations = candidate.get("evaluations", [])

    evaluation_map = {
        item["criterion"]: item
        for item in evaluations
    }

    score = 0.0

    for criterion, weight in weights.items():
        evaluation = evaluation_map.get(criterion)

        if evaluation is None:
            continue

        effective_status = evaluation.get(
            "effective_status",
            "unknown",
        )

        if effective_status == "supported":
            score += weight

    return round(score, 4)