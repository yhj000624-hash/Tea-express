from personalized_ranking import (
    calculate_weights,
    calculate_candidate_score,
)


def main():
    weights = calculate_weights(
        {"rest", "conversation_company"}
    )

    assert abs(sum(weights.values()) - 1.0) < 1e-9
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


if __name__ == "__main__":
    main()