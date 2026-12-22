# 비동기 실행, JSON 처리, 파일 경로 관리
import asyncio
import json
import time
from datetime import datetime, timezone
from pathlib import Path

# 환경변수 로딩과 ADK 실행에 필요한 도구
from dotenv import load_dotenv
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types
from .usage_tracker import api_usage

# 1. 현재 파일이 들어 있는 폴더를 기준으로 .env 읽기
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env", override=True)

# 환경변수를 읽은 뒤 Agent 가져오기
from .agent import root_agent, parse_json_output

# 2. 세션에 있는 단계별 결과를 파일로 저장하는 함수(저장하는 방법을 정의)
def save_stage_outputs(state, output_dir):
    output_dir.mkdir(parents=True, exist_ok=True)

    outputs = {
        "generated_queries": "query_response.txt",
        "search_results": "workflow_search_results.json",
        "extracted_candidates": "candidate_response.txt",
        "deduplicated_candidates": "deduplicated_candidates.json",
        "initial_assessments": "initial_assessments.json",
        "initial_review_results": "initial_review_results.json",
        "review_candidates": "review_candidates.json",
        "follow_up_targets": "follow_up_targets.json",
        "follow_up_plan": "follow_up_plan.json",
        "follow_up_results": "follow_up_results.json",
        "reassessment_candidates": "reassessment_candidates.json",
        "reassessments": "reassessments.json",
        "final_results": "final_results.json",
        "initial_quality_audit": "initial_quality_audit.json",
        "follow_up_quality_audit": "follow_up_quality_audit.json",
        "initial_assessment_ids": "initial_assessment_ids.json",
        "follow_up_plan_ids": "follow_up_plan_ids.json",
        "reassessment_ids": "reassessment_ids.json",
        "assessment_id_input": "assessment_id_input.json",
        "follow_up_id_input": "follow_up_id_input.json",
    }

    for key, filename in outputs.items():
        value = state.get(key)

        if value is None:
            continue

        if isinstance(value, str):
            try:
                parsed = json.loads(value)
                text = json.dumps(
                    parsed,
                    ensure_ascii=False,
                    indent=2,
                )
            except json.JSONDecodeError:
                # JSON이 아닌 일반 텍스트 출력은 그대로 저장
                text = value
        else:
            text = json.dumps(
                value,
                ensure_ascii=False,
                indent=2,
            )

        path = output_dir / filename
        path.write_text(
            text,
            encoding="utf-8",
        )

        print("단계 결과 저장:", path)

    # API 사용량 저장
    usage_path = output_dir / "api_usage.json"

    usage_data = api_usage.to_dict()

    usage_path.write_text(
        json.dumps(
            usage_data,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print(
        "API 사용량 저장:",
        usage_path,
    )


async def main(
    region: str,
    user_request: str,
    target_segments: list[str],
):
    if not isinstance(region, str) or not region.strip():
        raise ValueError("region은 비어 있지 않은 문자열이어야 합니다.")

    if not isinstance(user_request, str) or not user_request.strip():
        raise ValueError("user_request는 비어 있지 않은 문자열이어야 합니다.")

    start_time = time.perf_counter()
    llm_usage_event_count = 0

    # 실행별 API usage 초기화
    api_usage.gemini_input_tokens = 0
    api_usage.gemini_output_tokens = 0
    api_usage.gemini_total_tokens = 0
    api_usage.tavily_search_calls = 0
    api_usage.tavily_extract_calls = 0

    # 3. 이번 실행의 설정
    app_name = "tea_search_workflow"
    user_id = "local_user"
    regions = [region]
    queries_per_segment = 1

    # 실행마다 별도의 저장 폴더 사용
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    output_dir = BASE_DIR / "outputs" / run_id

    # 4. 단계들이 데이터를 공유할 세션 생성
    session_service = InMemorySessionService()
    session = await session_service.create_session(
        app_name=app_name,
        user_id=user_id,
        state={
            "regions": regions,
            "user_request": user_request,
            "target_segments": target_segments,
            "queries_per_segment": queries_per_segment,
            "max_candidates": 5,
            "max_source_age_days": 365,
            "invalid_quote_policy": "exclude",
        },
    )

    # 5. agent.py의 Workflow를 실행할 Runner 생성
    runner = Runner(
        agent=root_agent,
        app_name=app_name,
        session_service=session_service,
    )

    message = types.Content(
        role="user",
        parts=[
            types.Part(
                text=(
                    "세션 설정에 따라 검색어 생성, 실제 검색, "
                    "장소 후보 추출을 순서대로 수행하세요."
                )
            )
        ],
    )

    # 6. Workflow 실행
    execution_success = False
    error_type = None
    error_message = None
    final_candidate_count = None
    updated_session = None

    try:
        async for event in runner.run_async(
            user_id=user_id,
            session_id=session.id,
            new_message=message,
        ):
            usage = getattr(
                event,
                "usage_metadata",
                None,
            )

            if usage is not None:
                llm_usage_event_count += 1

                input_tokens = (
                    getattr(
                        usage,
                        "prompt_token_count",
                        0,
                    )
                    or 0
                )

                output_tokens = (
                    getattr(
                        usage,
                        "candidates_token_count",
                        None,
                    )
                    or getattr(
                        usage,
                        "response_token_count",
                        0,
                    )
                    or 0
                )

                total_tokens = (
                    getattr(
                        usage,
                        "total_token_count",
                        0,
                    )
                    or 0
                )

                api_usage.add_gemini(
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    total_tokens=total_tokens,
                )

            if event.is_final_response():
                print(
                    f"단계 응답 수신: "
                    f"{event.author}"
                )

        # 7. Workflow가 끝난 경우 세션 결과 확인
        updated_session = await session_service.get_session(
            app_name=app_name,
            user_id=user_id,
            session_id=session.id,
        )

        if updated_session is None:
            raise ValueError("실행 결과 세션을 찾을 수 없습니다.")

        required_outputs = (
            "generated_queries",
            "search_results",
            "extracted_candidates",
            "deduplicated_candidates",
            "initial_assessments",
            "initial_review_results",
            "review_candidates",
            "follow_up_targets",
            "follow_up_plan",
            "follow_up_results",
            "reassessment_candidates",
            "reassessments",
            "final_results",
            "initial_quality_audit",
            "follow_up_quality_audit",
        )

        # LLM이 직접 작성한 결과는 코드 블록이 붙을 수 있습니다.
        model_output_keys = {
            "generated_queries",
            "extracted_candidates",
            "initial_assessments",
            "follow_up_plan",
            "reassessments",
            "initial_quality_audit",
            "follow_up_quality_audit",
        }

        for key in required_outputs:
            value = updated_session.state.get(key)

            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{key} 결과가 없습니다.")

            if key in model_output_keys:
                parse_json_output(value)
            else:
                json.loads(value)

        final_data = json.loads(
            updated_session.state["final_results"]
        )

        final_candidate_count = len(
            final_data["candidates"]
        )

        execution_success = True

    except Exception as e:
        error_type = type(e).__name__
        error_message = str(e)

        print(
            "실행 실패:",
            error_type,
            error_message,
        )

    finally:
        # 실제 pipeline 실행 시간 측정
        end_time = time.perf_counter()
        response_time_sec = end_time - start_time

        # 실패하더라도 현재까지 확보한 세션 결과 저장
        updated_session = await session_service.get_session(
            app_name=app_name,
            user_id=user_id,
            session_id=session.id,
        )

        if updated_session is not None:
            save_stage_outputs(
                updated_session.state,
                output_dir,
            )

        benchmark_metrics = {
            "response_time_sec": round(
                response_time_sec,
                3,
            ),
            "llm_usage_event_count":
                llm_usage_event_count,
            "gemini_input_tokens":
                api_usage.gemini_input_tokens,
            "gemini_output_tokens":
                api_usage.gemini_output_tokens,
            "gemini_total_tokens":
                api_usage.gemini_total_tokens,
            "search_call_count":
                api_usage.tavily_search_calls,
            "page_read_count":
                api_usage.tavily_extract_calls,
            "final_candidate_count":
                final_candidate_count,
            "execution_success":
                execution_success,
            "error_type":
                error_type,
            "error_message":
                error_message,
        }

        benchmark_path = (
            output_dir / "benchmark_metrics.json"
        )

        benchmark_path.write_text(
            json.dumps(
                benchmark_metrics,
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

        print(
            f"전체 응답 시간: "
            f"{response_time_sec:.3f}초"
        )

        print(
            "Benchmark metrics:",
            benchmark_path,
        )

        print(
            "결과 폴더:",
            output_dir,
        )

        if execution_success:
            print(
                f"최종 검토 후보: "
                f"{final_candidate_count}곳"
            )
if __name__ == "__main__":
    region = input("검색 지역을 입력하세요: ").strip()
    user_request = input("사용자 요청을 입력하세요: ").strip()

    segments_text = input(
        "대상 segment를 쉼표로 구분하여 입력하세요 "
        "(예: S3 또는 S3,S5): "
    ).strip().upper()

    target_segments = [
        segment.strip()
        for segment in segments_text.split(",")
        if segment.strip()
    ]

    asyncio.run(
        main(
            region=region,
            user_request=user_request,
            target_segments=target_segments,
        )
    )