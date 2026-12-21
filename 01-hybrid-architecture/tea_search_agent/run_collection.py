import asyncio
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types
# 환경변수를 읽은 다음 기존 Agent와 저장 함수를 가져옵니다.
from .agent import root_agent
from .ranking import (
    save_candidates, #JSON 구조 검사와 저장
    deduplicate_candidates, # 같은 장소 병합
    attach_follow_up_results, # 추가 조사 결과를 후보에 연결
    rank_candidates, # 후보 순서 정렬
)


# 1. 이 파일과 같은 폴더에 있는 .env를 읽습니다.
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env", override=True)



async def main(user_request: str):
    #time.perf_counter()를 쓰는 이유: 실제 elapsed time 측정에 적합
    start_time = time.perf_counter()

    # 2. 이번 실행에 사용할 새 세션을 만듭니다.
    session_service = InMemorySessionService()

    session = await session_service.create_session(
        app_name="tea_search_agent",
        user_id="local_user",
    )

    runner = Runner(
        agent=root_agent,
        app_name="tea_search_agent",
        session_service=session_service,
    )

    # 3. S2~S5 네 번 검색으로 확장
    prompt = (
        # Benchmark에서 전달된 실제 사용자 요청
        f"사용자 요청: {user_request}\n"

        # 초기 S2~S5 검색 실행 규칙
        "위 사용자 요청의 지역과 조건을 반영하여 "
        "S2~S5별 검색어를 각각 1개 생성하세요. "
        "각 검색어로 search_places를 한 번씩, 총 네 번 호출하세요. "
        "재시도나 추가 검색은 하지 마세요. "
        "각 검색 결과에서 주로 소개된 장소를 후보로 추출하세요. "
        "discovered_by에는 실제 발견한 segment와 query를 기록하세요. "
        "최종 응답은 instruction에 정의된 candidates 목록을 가진 "
        "JSON 객체만 출력하세요. "
        "모든 후보의 collection_status는 pending으로 두세요. "
        "검색 결과가 없으면 candidates를 빈 목록으로 반환하세요."
        # 추가 조사 테스트 범위와 종료 조건
        "초기 S2~S5 검색이 끝난 뒤 후보 중 첫 번째 장소 하나만 추가 조사하세요. "
        "추가 조사는 follow_up_search 또는 follow_up_read_page만 사용하세요. "
        "해당 장소의 place_id는 후보 이름을 공백 없이 이어서 만든 값을 사용하세요. "
        "예: 아름다운차박물관 → 아름다운차박물관. "
        "추가 조사 도구가 blocked를 반환하면 더 시도하지 마세요. "
        "이번 실행에서는 추가 조사 대상 장소를 한 곳만 처리하세요. "
        "추가 조사 도구의 place_id는 반드시 조사 대상 후보의 name과 완전히 같은 문자열을 사용하세요. "
        "검색어, 행사명, 프로그램명으로 place_id를 만들지 마세요. " # place_id를 후보의 name에서만 만들도록 강제
        #실제 후보에 초기 ranking을 연결
        "각 후보에 discovered_by의 segment에 맞는 assessments를 추가하세요. "
        "각 assessment에는 criterion, status, evidence, source_url, condition을 넣으세요. "
        "status는 supported, contradicted, unknown 중 하나만 사용하세요. "
        "근거가 부족하면 unknown으로 두고 contradicted로 추측하지 마세요. "
        "각 후보에 assessments의 status를 집계한 fit을 추가하세요. "
        "fit에는 supported, contradicted, unknown의 개수를 넣으세요. "
        #초기 Ranking과 추가 조사 후 Reranking을 같은 파일에 남기기
        "추가 조사 전 근거만 사용한 초기 평가 집계를 fit_before_follow_up에 기록하세요. "
        "추가 조사 결과까지 반영한 최종 평가 집계를 fit에 기록하세요. "
    )

    message = types.Content(
        role="user",
        parts=[types.Part(text=prompt)],
    )

    final_text = ""
    llm_usage_event_count = 0
    gemini_input_tokens = 0
    gemini_output_tokens = 0
    gemini_total_tokens = 0

    search_call_count = 0 # 초기 검색 도구를 몇 번 호출했는지
    search_responses = [] # 초기 검색 결과 목록 

    # 추가 조사 호출과 반환을 기록
    follow_up_call_count = 0 # follow_up_search 또는 follow_up_read_page를 몇 번 호출했는지
    follow_up_search_count = 0 # follow_up_search를 몇 번 호출했는지
    follow_up_read_page_count = 0 # follow_up_read_page를 몇 번 호출했는지
    follow_up_response_count = 0 # 추가 조사 도구가 몇 번 반환했는지
    follow_up_events = [] # 추가 조사 도구의 호출·반환 기록

    print("Agent 실행을 시작합니다.")

    # 4. 실행 중 발생하는 도구 호출·반환·최종 응답을 읽습니다.
    async for event in runner.run_async(
        user_id="local_user",
        session_id=session.id,
        new_message=message,
    ):

        usage = getattr(event, "usage_metadata", None)

        if usage is not None:
            llm_usage_event_count += 1

            input_tokens = getattr(
                usage,
                "prompt_token_count",
                0,
            ) or 0

            output_tokens = getattr(
                usage,
                "candidates_token_count",
                0,
            ) or 0

            total_tokens = getattr(
                usage,
                "total_token_count",
                0,
            ) or 0

            gemini_input_tokens += input_tokens
            gemini_output_tokens += output_tokens
            gemini_total_tokens += total_tokens
        
        if not event.content or not event.content.parts:
            continue

        for part in event.content.parts:
            call = part.function_call

            if call and call.name == "search_places":
                search_call_count += 1
                print("초기 검색 도구 호출 확인")

            if call and call.name in (
                "follow_up_search",
                "follow_up_read_page",
            ):
                follow_up_call_count += 1

                if call.name == "follow_up_search":
                    follow_up_search_count += 1

                elif call.name == "follow_up_read_page":
                    follow_up_read_page_count += 1

                follow_up_events.append({
                    "type": "call",
                    "tool": call.name,
                    "arguments": dict(call.args or {}),
                })
                print("추가 조사 도구 호출:", call.name)

            response = part.function_response
            if response and response.name == "search_places":
                search_responses.append({
                    "received_at": datetime.now(timezone.utc).isoformat(),
                    "response": dict(response.response or {}),
                })
                print("초기 검색 도구 반환 확인")

            if response and response.name in (
                "follow_up_search",
                "follow_up_read_page",
            ):
                follow_up_response_count += 1
                follow_up_events.append({
                    "type": "response",
                    "tool": response.name,
                    "response": dict(response.response or {}),
                })
                print("추가 조사 도구 반환:", response.name)

        if event.is_final_response():
            final_text = "".join(
                part.text
                for part in event.content.parts
                if part.text and not part.thought
            )

    # 5. JSON 해석에 실패해도 다시 검색하지 않도록 원본을 남깁니다.
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")

    raw_path = BASE_DIR / f"agent_response_{run_id}.txt"
    raw_path.write_text(final_text, encoding="utf-8")

    search_path = BASE_DIR / f"search_results_{run_id}.json"
    search_path.write_text(
        json.dumps(search_responses, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    follow_up_path = BASE_DIR / f"follow_up_results_{run_id}.json"
    follow_up_path.write_text(
        json.dumps(follow_up_events, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print("모델 응답 원본:", raw_path)
    print("검색 반환 원본:", search_path)
    print("추가 조사 기록:", follow_up_path)


    # 6. 실제 검색 성공 여부와 JSON 문법을 확인합니다.
    if search_call_count != 4 or len(search_responses) != 4:
        raise ValueError(
            "이번 테스트는 검색 호출과 반환이 각각 4건이어야 합니다."
        )

    if any(
        item["response"].get("status") != "success"
        for item in search_responses
    ):
        raise ValueError(
            "일부 검색이 실패했습니다. 저장된 검색 원본을 확인하세요."
        )

    if not final_text.strip():
        raise ValueError("Agent의 최종 텍스트 응답이 없습니다.")

   
    json_text = final_text.strip()  #응답 맨 앞/뒤의 공백과 줄바꿈을 없애기
    lines = json_text.splitlines()  #한 줄씩 잘라서 리스트로 만드는 것

    # 응답 전체가 마크다운 코드 블록(''')으로 감싸졌을 때만 바깥 표시 제거
    if (
        len(lines) >= 3
        and lines[0].strip().lower() in ("```json", "```")
        and lines[-1].strip() == "```"
    ):
        json_text = "\n".join(lines[1:-1]).strip() #lines[1:-1] : 첫 줄과 마지막 줄을 빼고 가운데만 가져와라 

    try:
        data = json.loads(json_text)

        candidates = data.get("candidates", [])

        
    except json.JSONDecodeError as error:
        raise ValueError(
            "Agent 응답이 올바른 JSON이 아닙니다. "
            "저장된 agent_response 파일을 확인하세요."
        ) from error

    # 7. 추가 조사 결과를 해당 후보에 연결합니다.
    data = attach_follow_up_results(data, follow_up_events)

    # 병합 전 후보를 먼저 저장합니다.
    save_candidates(
        data,
        f"candidates_before_merge_{run_id}.json",
    )

    before_count = len(data["candidates"])

    # 이름과 주소가 같은 후보를 하나로 합칩니다.
    data["candidates"] = deduplicate_candidates(
        data["candidates"]
    )

    # 중복 제거 후 최종 후보를 저장합니다. 
    # 이 정렬은 현재 fit["supported"]가 있는 후보를 전제
    ranked_candidates = rank_candidates(
        data["candidates"]
    )

    data["candidates"] = ranked_candidates

    # 추가 조사 전후의 순위를 계산합니다.
    ranking_before = sorted(
        data["candidates"],
        key=lambda candidate: candidate.get(
            "fit_before_follow_up",
            {"supported": 0},
        ).get("supported", 0),
        reverse=True,
    )

    ranking_after = rank_candidates(data["candidates"])

    data["ranking_before_follow_up"] = [
        candidate["name"]
        for candidate in ranking_before
    ]

    data["ranking_after_follow_up"] = [
        candidate["name"]
        for candidate in ranking_after
    ]

    data["candidates"] = ranking_after

    end_time = time.perf_counter()
    response_time_sec = end_time - start_time

    data["benchmark_metrics"] = {
        "response_time_sec": round(response_time_sec, 3),

        "llm_usage_event_count": llm_usage_event_count,
        "gemini_input_tokens": gemini_input_tokens,
        "gemini_output_tokens": gemini_output_tokens,
        "gemini_total_tokens": gemini_total_tokens,

        "search_call_count": search_call_count,
        "follow_up_call_count": follow_up_call_count,
        "follow_up_search_count": follow_up_search_count,
        "follow_up_read_page_count": follow_up_read_page_count,
    }

    saved_path = save_candidates(
        data,
        f"collected_candidates_{run_id}.json",
    )

    print(
        f"중복 제거: {before_count}곳 "
        f"→ {len(data['candidates'])}곳"
    )
    print("후보 저장 완료:", saved_path)
    print(f"전체 응답 시간: {response_time_sec:.3f}초")

if __name__ == "__main__":
    user_request = input("사용자 요청을 입력하세요: ").strip()

    if not user_request:
        raise ValueError("사용자 요청이 비어 있습니다.")

    asyncio.run(main(user_request))