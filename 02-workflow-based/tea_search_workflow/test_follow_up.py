import asyncio
import json
from types import SimpleNamespace
from unittest.mock import patch

from . import agent


def make_state(
    action_count=3,
    used=0,
    include_high=True,
    include_medium=False,
    action_criteria=None,
):
    """가짜 후보 한 곳과 추가 검색 계획을 만듭니다."""

    unknown_assessments = []

    if include_high:
        unknown_assessments.append({
            "criterion": "rest",
            "status": "unknown",
            "evidence_strength": "none",
            "follow_up_priority": "high",
        })

    if include_medium:
        unknown_assessments.append({
            "criterion": "conversation_company",
            "status": "unknown",
            "evidence_strength": "weak",
            "follow_up_priority": "medium",
        })

    target = {
        "place_id": "place_001",
        "name": "테스트찻집",
        "evidence": [],
        "unknown_assessments": unknown_assessments,
    }

    if action_criteria is None:
        action_criteria = ["rest"]

    actions = [
        {
            "action": "search",
            "query": f"테스트찻집 추가 조사 정보 {index}",
            "url": None,
            "target_criteria": action_criteria,
        }
        for index in range(action_count)
    ]

    return {
        "follow_up_targets": json.dumps(
            {"targets": [target]}
        ),
        "follow_up_plan": json.dumps({
            "plans": [{
                "place_id": "place_001",
                "actions": actions,
                "reason": "미확인 항목 확인",
            }]
        }),
        "follow_up_counts": {
            "place_001": used
        },
    }


async def run_step(state):
    context = SimpleNamespace(state=state)

    # 현재 설치된 ADK의 노드 내부 함수를 직접 검사합니다.
    # Runner·Gemini는 실행하지 않습니다.
    async for _ in agent.execute_follow_up_step._func(context):
        pass


async def expect_rejection(state, label):
    fake_response = {
        "status": "success",
        "results": [],
        "error": None,
    }

    with patch.object(
        agent,
        "search_places",
        return_value=fake_response,
    ) as search:

        try:
            await run_step(state)

        except ValueError:
            print("통과:", label)

        else:
            raise AssertionError(
                f"잘못된 추가 조사 계획을 허용했습니다: {label}"
            )

        search.assert_not_called()


async def main():
    fake_response = {
        "status": "success",
        "results": [],
        "error": None,
    }

    # --------------------------------------------------
    # 1. 3회 계획이면 검색도 정확히 3회
    # --------------------------------------------------

    state = make_state()

    with patch.object(
        agent,
        "search_places",
        return_value=fake_response,
    ) as search:

        await run_step(state)

        assert search.call_count == 3

    assert state["follow_up_counts"]["place_001"] == 3

    print("통과: 최대 3회 실행")

    # --------------------------------------------------
    # 2. 이미 2회 사용했다면 1회만 더 실행
    # --------------------------------------------------

    state = make_state(
        used=2,
    )

    with patch.object(
        agent,
        "search_places",
        return_value=fake_response,
    ) as search:

        await run_step(state)

        assert search.call_count == 1

    assert state["follow_up_counts"]["place_001"] == 3

    print("통과: 기존 사용 횟수 반영")

    # --------------------------------------------------
    # 3. 4회 계획은 검색 전에 거절
    # --------------------------------------------------

    state = make_state(
        action_count=4,
    )

    await expect_rejection(
        state,
        "초과 계획은 API 호출 전에 차단",
    )

    # --------------------------------------------------
    # 4. 검색 실패도 사용 횟수에 포함하고 기록
    # --------------------------------------------------

    state = make_state(
        action_count=1,
    )

    with patch.object(
        agent,
        "search_places",
        side_effect=RuntimeError("가짜 오류"),
    ):
        await run_step(state)

    result = json.loads(
        state["follow_up_results"]
    )

    assert (
        state["follow_up_counts"]["place_001"]
        == 1
    )

    assert (
        result["records"][0]["response"]["status"]
        == "error"
    )

    print(
        "통과: 실패한 요청도 횟수와 오류 기록에 반영"
    )

    # --------------------------------------------------
    # 5. unknown / none = high 조사 허용
    # --------------------------------------------------

    state = make_state(
        action_count=1,
        include_high=True,
        include_medium=False,
        action_criteria=["rest"],
    )

    with patch.object(
        agent,
        "search_places",
        return_value=fake_response,
    ) as search:

        await run_step(state)

        assert search.call_count == 1

    print(
        "통과: unknown / none의 high priority 조사 허용"
    )

    # --------------------------------------------------
    # 6. high가 없으면 medium 조사 허용
    # --------------------------------------------------

    state = make_state(
        action_count=1,
        include_high=False,
        include_medium=True,
        action_criteria=["conversation_company"],
    )

    with patch.object(
        agent,
        "search_places",
        return_value=fake_response,
    ) as search:

        await run_step(state)

        assert search.call_count == 1

    print(
        "통과: high가 없을 때 unknown / weak 조사 허용"
    )

    # --------------------------------------------------
    # 7. high가 있는데 medium만 조사하면 거절
    # --------------------------------------------------

    state = make_state(
        action_count=1,
        include_high=True,
        include_medium=True,
        action_criteria=["conversation_company"],
    )

    await expect_rejection(
        state,
        "high가 있는데 medium만 조사하는 계획 차단",
    )

    # --------------------------------------------------
    # 8. high와 medium을 함께 조사하면 허용
    # --------------------------------------------------

    state = make_state(
        action_count=1,
        include_high=True,
        include_medium=True,
        action_criteria=[
            "rest",
            "conversation_company",
        ],
    )

    with patch.object(
        agent,
        "search_places",
        return_value=fake_response,
    ) as search:

        await run_step(state)

        assert search.call_count == 1

    print(
        "통과: high와 medium을 함께 조사하는 계획 허용"
    )


if __name__ == "__main__":
    asyncio.run(main())