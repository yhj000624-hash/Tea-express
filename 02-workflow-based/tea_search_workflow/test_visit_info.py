from copy import deepcopy
from urllib.parse import urlparse, parse_qs

from .visit_info import attach_visit_info


def main():
    candidate = {
        "candidate_id": "place_001",
        "name": "테스트 찻집",
        "address": "서울 종로구 인사동길 1",
        "collection_status": "pending",
        "fit": {"supported": 1, "contradicted": 0, "unknown": 7},
        "raw_sources": [{
            "source_id": "source_001",
            "source_url": "https://example.com",
            "content": "테스트 찻집 공식 안내. 화~일 10:00~18:00, 월요일 휴무.",
        }],
        "quality_checks": [{
            "source_id": "source_001",
            "place_match": "matched",
            "region_match": "matched",
            "published_on": None,
            "opening_hours": {
                "text": "화~일 10:00~18:00, 월요일 휴무.",
                "official_source_quote": "테스트 찻집 공식 안내.",
            },
        }],
    }

    original = {"candidates": [candidate]}
    snapshot = deepcopy(original)
    result = attach_visit_info(original)
    updated = result["candidates"][0]

    assert original == snapshot
    assert updated["fit"] == candidate["fit"]
    assert updated["collection_status"] == "pending"
    assert updated["visit_info"]["opening_hours"][0]["retrieved_at"] is None
    print("PASS: hours preserved; original, fit and status unchanged")

    link = updated["visit_info"]["map_search"]
    query = parse_qs(urlparse(link["url"]).query)["query"][0]
    assert link["kind"] == "search"
    assert candidate["name"] in query
    assert candidate["address"] in query
    print("PASS: map search contains name and address")

    missing = deepcopy(original)
    missing["candidates"][0]["quality_checks"] = []
    assert attach_visit_info(missing)["candidates"][0]["visit_info"][
        "opening_hours"
    ] is None
    print("PASS: missing hours remain null")

    mismatch = deepcopy(original)
    mismatch["candidates"][0]["quality_checks"][0]["place_match"] = "mismatched"
    assert attach_visit_info(mismatch)["candidates"][0]["visit_info"][
        "opening_hours"
    ] is None
    print("PASS: other place hours excluded")

    invalid = deepcopy(original)
    invalid["candidates"][0]["quality_checks"][0]["opening_hours"]["text"] = (
        "매일 24시간"
    )
    try:
        attach_visit_info(invalid)
    except ValueError:
        print("PASS: invented hours blocked")
    else:
        raise AssertionError("원본에 없는 영업시간을 차단하지 못했습니다.")

    assert attach_visit_info({"candidates": []})["candidates"] == []
    print("PASS: empty candidates handled")


if __name__ == "__main__":
    main()