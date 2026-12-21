import copy
import json
from pathlib import Path

from main_orchestrator import run_pipeline
import orchestrator_source

BASE_DIR = Path(__file__).parent / "examples"


def build_fixtures():
    evaluation_result = json.loads(
        (BASE_DIR / "test_evaluation_output.json")
        .read_text(encoding="utf-8")
    )

    candidate_a = evaluation_result["candidates"][0]
    candidate_a["name"] = "Tea House A"

    candidate_b = copy.deepcopy(candidate_a)
    candidate_b["name"] = "Tea House B"
    candidate_b["address"] = "Seoul, Test Address B"

    for evaluation in candidate_b["evaluations"]:
        if evaluation["criterion"] == "rest":
            evaluation.update({
                "status": "unknown",
                "evidence_strength": "none",
                "reason": "No evidence available.",
                "quote": None,
                "source_url": None,
            })

        elif evaluation["criterion"] == "tea_expertise":
            evaluation.update({
                "status": "supported",
                "evidence_strength": "moderate",
                "reason": "Professional tea guidance is available.",
                "quote": "We provide professional tea guidance.",
                "source_url": "https://example.com/tea-house-b",
            })

    evaluation_result["candidates"] = [
        candidate_a,
        candidate_b,
    ]

    return evaluation_result

def build_search_result(evaluation_result):
    return {
        "candidates": [
            {
                "name": candidate["name"],
                "address": candidate["address"],
                "evidence": [],
                "unresolved_questions": [],
            }
            for candidate in evaluation_result["candidates"]
        ]
    }


def build_review_result(evaluation_result):
    return {
        "reviews": [
            {
                "place_name": candidate["name"],
                "criterion": evaluation["criterion"],
                "review_status": "pass",
                "review_reason": "Accepted for integration testing.",
            }
            for candidate in evaluation_result["candidates"]
            for evaluation in candidate["evaluations"]
        ]
    }

def fake_verify_source_quote(source_url, quote):
    return {
        "source_verification_status": "verified",
    }

async def test_personalized_ranking_integration(monkeypatch):

    monkeypatch.setattr(
        orchestrator_source,
        "verify_source_quote",
        fake_verify_source_quote,
    )

    evaluation_result = build_fixtures()
    search_result = build_search_result(evaluation_result)
    review_result = build_review_result(evaluation_result)

    async def fake_runner(agent, payload, stage_name):
        if agent.name == "intent_agent":
            return {
                "location": "Seoul",
                "activities": [],
                "atmosphere": [],
                "companions": [],
                "preferences": [],
                "preferred_criteria": ["rest"],
            }

        if agent.name == "search_agent":
            return copy.deepcopy(search_result)

        if agent.name == "evaluation_agent":
            return copy.deepcopy(evaluation_result)

        if agent.name == "reviewer_agent":
            return copy.deepcopy(review_result)

        raise AssertionError(f"Unexpected agent: {agent.name}")

    result = await run_pipeline(
        "I want a quiet tea house to relax in Seoul.",
        agent_runner=fake_runner,
    )

    assert result["status"] == "success"
    assert len(result["candidates"]) == 2

    ranked = result["ranked_candidates"]

    assert len(ranked) == 2
    assert ranked[0]["name"] == "Tea House A"
    assert ranked[1]["name"] == "Tea House B"

    assert ranked[0]["ranking_score"] == 0.3
    assert ranked[1]["ranking_score"] == 0.1