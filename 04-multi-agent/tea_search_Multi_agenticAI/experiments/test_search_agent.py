
import asyncio
import json
from pathlib import Path

from dotenv import load_dotenv
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from search_validation import validate_search_result


load_dotenv(dotenv_path=Path(__file__).with_name(".env"))


async def main():
    from search_agent import search_agent

    service = InMemorySessionService()

    await service.create_session(
        app_name="tea_express_search_test",
        user_id="test_user",
        session_id="search_test_1",
    )

    runner = Runner(
        agent=search_agent,
        app_name="tea_express_search_test",
        session_service=service,
    )

    message = types.Content(
        role="user",
        parts=[
            types.Part(
                text=(
                    "location: 서울 인사동\n"
                    "purpose: 한국차를 마실 수 있는 찻집 찾기\n"
                    "preferences: 전통적인 분위기\n"
                    "constraints: 없음\n"
                    "investigation_requests: 없음\n\n"
                    "검색 후보는 최대 2곳만 반환하세요. "
                    "필요한 검색과 근거 수집을 수행하고 "
                    "Output Contract에 맞는 JSON만 반환하세요."
                )
            )
        ],
    )

    final_text = None

    async for event in runner.run_async(
        user_id="test_user",
        session_id="search_test_1",
        new_message=message,
    ):
        for call in event.get_function_calls() or []:
            print(f"[TOOL CALL] {call.name}")

        for response in event.get_function_responses() or []:
            print(f"[TOOL RESULT] {response.name}")

        if event.is_final_response():
            parts = getattr(event.content, "parts", None) or []
            content = "".join(
                part.text
                for part in parts
                if isinstance(getattr(part, "text", None), str)
            )

            if content.strip():
                final_text = content

    if not final_text:
        print("[ERROR] Search Agent returned no final response")
        return

    print("\n[SEARCH AGENT OUTPUT]")
    print(final_text)

    try:
        cleaned = final_text.strip()

        if cleaned.startswith("```"):
            lines = cleaned.splitlines()
            if len(lines) >= 3 and lines[-1].strip() == "```":
                cleaned = "\n".join(lines[1:-1])

        result = json.loads(cleaned)

    except json.JSONDecodeError as exc:
        print(f"\n[JSON ERROR] {exc}")
        return

    errors = validate_search_result(result)

    if errors:
        print("\n[VALIDATION FAILED]")
        for error in errors:
            print("-", error)
    else:
        print("\n[VALIDATION PASSED]")
        print("Search Agent Output Contract is valid.")


if __name__ == "__main__":
    asyncio.run(main())
