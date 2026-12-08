from types import SimpleNamespace

from .agent import _use_follow_up_budget


def main():
    context = SimpleNamespace(state={})

    for expected in (1, 2, 3):
        result = _use_follow_up_budget(context, "jidaebang")
        print(result)
        assert result["allowed"] is True
        assert result["used"] == expected

    blocked = _use_follow_up_budget(context, "jidaebang")

    print(blocked)

    assert blocked["allowed"] is False
    assert blocked["used"] == 3
    assert blocked["remaining"] == 0

    other_place = _use_follow_up_budget(context, "insadong-teahouse")

    assert other_place["allowed"] is True
    assert other_place["used"] == 1

    print("통과: 장소별 추가 탐색 한도가 독립적으로 적용됩니다.")


if __name__ == "__main__":
    main()