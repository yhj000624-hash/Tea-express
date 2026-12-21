from personalized_ranking import (
    calculate_weights,
    calculate_candidate_score,
    rank_candidates,
)


def main():
    weights = calculate_weights(
        {"rest", "conversation_company"}
    )

    assert abs(sum(weights.values()) - 1.0) < 1e-9
    #선호 조건의 가중치가 더 높은지 확인: 개인화 검증
    assert weights["rest"] > weights["tea_expertise"] 

    print("[PASS] Personalized weights calculated")

    candidate = {
        "evaluations": [
            {
                "criterion": "rest",
                "effective_status": "supported",
            },
            {
                "criterion": "conversation_company",
                "effective_status": "unknown",
            },
            {
                "criterion": "tea_expertise",
                "effective_status": "supported",
            },
        ]
    }

    score = calculate_candidate_score(
        candidate,
        weights,
    )

    expected = (
        weights["rest"]
        + weights["tea_expertise"]
    )

    assert abs(score - expected) < 0.0001

    print("[PASS] Verified supported evidence contributes to score")
    print("[PASS] Unknown evidence does not increase score")

    try:
        calculate_weights({"invalid_criterion"})
    except ValueError:
        print("[PASS] Invalid ranking criterion rejected")
    else:
        raise AssertionError(
            "Invalid criterion should raise ValueError"
        )

    print("\n[ALL PERSONALIZED RANKING TESTS PASSED]")


def test_personalized_order():
    candidates = [
        {
            "name": "Tea House A",
            "recommendation_status": "eligible",
            "evaluations": [
                {
                    "criterion": "rest",
                    "effective_status": "supported",
                }
            ],
        },
        {
            "name": "Tea House B",
            "recommendation_status": "eligible",
            "evaluations": [
                {
                    "criterion": "tea_expertise",
                    "effective_status": "supported",
                }
            ],
        },
    ]

    rest_ranking = rank_candidates(candidates, {"rest"})
    expertise_ranking = rank_candidates(candidates, {"tea_expertise"})

    assert rest_ranking[0]["name"] == "Tea House A"
    assert expertise_ranking[0]["name"] == "Tea House B"

# 사용자가 휴식을 선호한다고 가정한 상황
def test_only_eligible_candidates():
    candidates = [
        {
            "name": "Tea House A",
            "recommendation_status": "eligible",
            "evaluations": [
                {
                    "criterion": "tea_expertise",
                    "effective_status": "supported",
                }
            ],
        },
        {
            "name": "Tea House B",
            "recommendation_status": "unresolved",
            "evaluations": [
                {
                    "criterion": "rest",
                    "effective_status": "supported",
                }
            ],
        },
        {
            "name": "Tea House C",
            "recommendation_status": "excluded",
            "evaluations": [
                {
                    "criterion": "rest",
                    "effective_status": "supported",
                }
            ],
        },
    ]

    ranked = rank_candidates(candidates, {"rest"})

    assert len(ranked) == 1
    assert ranked[0]["name"] == "Tea House A"

def test_ranking_basics():
    main()


if __name__ == "__main__":
    main()

