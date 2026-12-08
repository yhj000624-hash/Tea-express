
import asyncio
import json
from pathlib import Path

from dotenv import load_dotenv
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from reviewer_agent import reviewer_agent
from reviewer_validation import validate_review_result


BASE_DIR = Path(__file__).parent

load_dotenv(BASE_DIR / ".env")
load_dotenv(BASE_DIR.parent / ".env")

APP_NAME = "tea_express_reviewer_test"
USER_ID = "test_user"
SESSION_ID = "reviewer_test_session"


async def main():
    input_path = BASE_DIR / "test_reviewer_challenge_input.json"

    with open(input_path, "r", encoding="utf-8") as file:
        evaluation_result = json.load(file)

    review_items = []

    for candidate in evaluation_result["candidates"]:
        for evaluation in candidate["evaluations"]:
            review_items.append({
                "place_name": candidate["name"],
                "criterion": evaluation["criterion"],
                "status": evaluation["status"],
                "evidence_strength": evaluation["evidence_strength"],
                "reason": evaluation["reason"],
                "quote": evaluation.get("quote"),
                "source_url": evaluation.get("source_url"),
            })

    print(f"[REVIEW ITEMS] {len(review_items)}")

    print("\n[INPUT FILE]")
    print(input_path.name)

    print("\n[REST INPUT CHECK]")
    for item in review_items:
        if item["criterion"] == "rest":
            print("status:", item["status"])
            print("strength:", item["evidence_strength"])
            print("reason:", item["reason"])
            print("quote:", repr(item["quote"]))
            print("source_url:", item["source_url"])

    session_service = InMemorySessionService()

    await session_service.create_session(
        app_name=APP_NAME,
        user_id=USER_ID,
        session_id=SESSION_ID,
    )

    runner = Runner(
        agent=reviewer_agent,
        app_name=APP_NAME,
        session_service=session_service,
    )

    message = types.Content(
        role="user",
        parts=[
            types.Part(
                text=json.dumps(
                    evaluation_result,
                    ensure_ascii=False,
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
        raise RuntimeError("Reviewer returned no final response")

    print("\n[RAW REVIEWER RESPONSE]")
    print(repr(final_text))
    print("[END RAW RESPONSE]\n")

    # Remove optional Markdown JSON code fences.
    cleaned_text = final_text.strip()

    if cleaned_text.startswith("```json"):
        cleaned_text = cleaned_text[len("```json"):].strip()
    elif cleaned_text.startswith("```"):
        cleaned_text = cleaned_text[len("```"):].strip()

    if cleaned_text.endswith("```"):
        cleaned_text = cleaned_text[:-3].strip()

    review_result = json.loads(cleaned_text)

    output_path = BASE_DIR / "test_reviewer_output.json"

    with open(output_path, "w", encoding="utf-8") as file:
        json.dump(
            review_result,
            file,
            ensure_ascii=False,
            indent=2,
        )

    print("[OUTPUT SAVED]", output_path.name)

    errors = validate_review_result(
        review_items,
        review_result,
    )

    if errors:
        print("[VALIDATION FAILED]")
        for error in errors:
            print("-", error)
        raise SystemExit(1)

    print("[VALIDATION PASSED]")

    for review in review_result["reviews"]:
        print(
            review["criterion"],
            "->",
            review["review_status"],
        )

    print("[REVIEWER TEST COMPLETED]")


if __name__ == "__main__":
    asyncio.run(main())
