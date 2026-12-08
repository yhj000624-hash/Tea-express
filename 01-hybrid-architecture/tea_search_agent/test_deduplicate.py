from copy import deepcopy

from .ranking import deduplicate_candidates


def main():
    first = {
        "name": "가상 찻집",
        "address": "서울 테스트길 1",
        "discovered_by": [{"segment": "S2", "query": "테스트 산책 찻집"}],
        "evidence": [
            {
                "field": "주변 산책",
                "quote": "연습용 근거 A",
                "source_url": "https://example.com/a",
            }
        ],
        "collection_status": "pending",
    }

    second = deepcopy(first)
    second["name"] = "가상찻집"
    second["discovered_by"] = [
        {"segment": "S3", "query": "테스트 대화 찻집"}
    ]
    second["evidence"] = [
        {
            "field": "대화",
            "quote": "연습용 근거 B",
            "source_url": "https://example.com/b",
        }
    ]

    third = deepcopy(first)
    third["address"] = "서울 테스트길 2"

    result = deduplicate_candidates([first, second, third])

    assert len(result) == 2
    assert len(result[0]["discovered_by"]) == 2
    assert len(result[0]["evidence"]) == 2
    assert len(first["discovered_by"]) == 1

    print("통과: 같은 장소는 합치고, 다른 주소와 원본은 보존했습니다.")


if __name__ == "__main__":
    main()