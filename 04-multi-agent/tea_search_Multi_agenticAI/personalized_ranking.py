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


# 후보 필터링 및 정렬 함수 구현
#1. 사용자 선호 조건을 받아 가중치를 계산한다.
#2. eligible 상태인 후보만 선택한다.
#3. 각 후보의 점수를 계산한다.
#4. 점수가 높은 순서대로 정렬한다.
#5. 정렬된 후보 목록을 반환한다.
def rank_candidates(candidates, preferred_criteria=None):
    weights = calculate_weights(preferred_criteria)
    ranked_candidates = []

    for candidate in candidates:
        if candidate.get("recommendation_status") != "eligible":
            continue

        score = calculate_candidate_score(candidate, weights)

        ranked_candidates.append({
            **candidate,
            "ranking_score": score,
        })

    return sorted(
        ranked_candidates,
        key=lambda item: item["ranking_score"],
        reverse=True,
    )