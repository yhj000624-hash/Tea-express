
import asyncio
import json
import os
import re
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")
load_dotenv(BASE_DIR.parent / ".env")

from evaluation_agent import evaluation_agent


from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from evaluation_agent import evaluation_agent


BASE_DIR = Path(__file__).parent
APP_NAME = "tea_express_evaluation_test"
USER_ID = "test_user"
SESSION_ID = "evaluation_test_session"


def parse_json(text):
    text = text.strip()

    # Remove optional Markdown code fences.
    text = re.sub(
        r"^```(?:json)?\s*|\s*```$",
        "",
        text,
        flags=re.IGNORECASE,
    ).strip()

    return json.loads(text)


async def main():
    input_path = BASE_DIR / "test_evaluation_input.json"

    test_input = json.loads(
        input_path.read_text(encoding="utf-8")
    )

    session_service = InMemorySessionService()

    await session_service.create_session(
        app_name=APP_NAME,
        user_id=USER_ID,
        session_id=SESSION_ID,
    )

    runner = Runner(
        agent=evaluation_agent,
        app_name=APP_NAME,
        session_service=session_service,
    )

    message = types.Content(
        role="user",
        parts=[
            types.Part(
                text=(
                    "Evaluate the following candidates "
                    "according to your Principle and "
                    "Output Contract.\n\n"
                    + json.dumps(
                        test_input,
                        ensure_ascii=False,
                        indent=2,
                    )
                )
            )
        ],
    )

    final_text = None

    async for event in runner.run_async(
        user_id=USER_ID,
        session_id=SESSION_ID,
        new_message=message,
    ):
        if event.is_final_response():
            if event.content and event.content.parts:
                final_text = "".join(
                    part.text
                    for part in event.content.parts
                    if part.text
                )

    if not final_text:
        raise RuntimeError(
            "Evaluation Agent did not return a final response."
        )

    print("\n[EVALUATION AGENT OUTPUT]")
    print(final_text)

    result = parse_json(final_text)

    output_path = BASE_DIR / "test_evaluation_output.json"

    output_path.write_text(
        json.dumps(
            result,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print("\n[OUTPUT SAVED]")
    print(output_path)

    expected_criteria = {
        "tea_walk",
        "tea_exhibition_craft",
        "rest",
        "conversation_company",
        "korean_tea_learning",
        "korean_tea_experience",
        "tea_expertise",
        "guided_tasting",
    }

    candidates = result.get("candidates", [])

    assert isinstance(candidates, list)
    assert len(candidates) == 1

    for candidate in candidates:
        evaluations = candidate.get("evaluations", [])

        assert len(evaluations) == 8, (
            "Expected exactly 8 evaluations."
        )

        actual_criteria = [
            item.get("criterion")
            for item in evaluations
        ]

        assert set(actual_criteria) == expected_criteria
        assert len(set(actual_criteria)) == 8

        for item in evaluations:
            status = item.get("status")
            strength = item.get("evidence_strength")

            if status in {"supported", "contradicted"}:
                assert strength in {"strong", "moderate"}
                assert item.get("quote")
                assert item.get("source_url")

            elif status == "unknown":
                assert strength in {"weak", "none"}

                if strength == "weak":
                    assert item.get("quote")
                    assert item.get("source_url")
                else:
                    assert item.get("quote") is None
                    assert item.get("source_url") is None

            else:
                raise AssertionError(
                    f"Invalid status: {status}"
                )

    print("\n[VALIDATION PASSED]")
    print("Evaluation Agent returned all 8 criteria.")
    print("Status and evidence strength combinations are valid.")


if __name__ == "__main__":
    asyncio.run(main())
