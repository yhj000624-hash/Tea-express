import asyncio
import json
import os
from pathlib import Path

from dotenv import load_dotenv

from intent_agent import intent_agent
from intent_analysis import validate_search_intent
from main_orchestrator import run_agent


current_dir = Path(__file__).resolve().parent
load_dotenv(current_dir / ".env")


async def main():
    user_request = (
        "I want a peaceful place in Seoul where "
        "I can learn about Korean tea with my friend. "
        "English-speaking staff would be helpful."
    )

    result = await run_agent(
        agent=intent_agent,
        input_data={"user_request": user_request},
        stage_name="Intent",
    )

    print("[INTENT RESULT]")
    print(json.dumps(result, indent=2, ensure_ascii=False))

    errors = validate_search_intent(result)

    assert errors == [], errors
    assert result["location"] == "Seoul"
    assert "korean_tea_learning" in result["activities"]
    assert "peaceful" in result["atmosphere"]
    assert "friend" in result["companions"]
    assert "English-speaking staff" in result["preferences"]

    print("[PASS] Intent Agent natural-language extraction")


if __name__ == "__main__":
    asyncio.run(main())