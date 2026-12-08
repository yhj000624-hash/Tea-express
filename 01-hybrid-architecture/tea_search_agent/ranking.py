import json
from pathlib import Path
from copy import deepcopy

def count_supported(statuses: list[str]) -> int:
    """판단 상태 목록에서 supported의 개수를 반환합니다."""
    return statuses.count("supported")

def count_contradicted(statuses: list[str]) -> int:
    """판단 상태 목록에서 contradicted의 개수를 반환합니다."""
    return statuses.count("contradicted")

def count_unknown(statuses: list[str]) -> int:
    """판단 상태 목록에서 unknown의 개수를 반환합니다."""
    return statuses.count("unknown")

def summarize_fit(statuses: list[str]) -> dict:
    """각 판단 상태의 개수를 묶어서 반환합니다."""
    return {
        "supported": count_supported(statuses),
        "contradicted": count_contradicted(statuses),
        "unknown": count_unknown(statuses),
    }

def rank_candidates(candidates: list[dict]) -> list[dict]:
    return sorted(
        candidates, 
        key=lambda candidate: candidate["fit"]["supported"], 
        reverse=True

        )


# 중복 후보를 합치는 기능(예:s2와 s3검색에 각각 나와도 후보를 하나로 만들기)
def deduplicate_candidates(candidates: list[dict]) -> list[dict]:
    """이름과 주소가 일치하는 후보를 합치고 근거를 보존합니다."""
    merged = []
    index_by_key = {}

    for candidate in candidates:
        name = "".join(candidate["name"].split())
        address = "".join((candidate["address"] or "").split())

        # 이름 또는 주소가 없으면 자동으로 합치지 않는다.
        if not name or not address:
            merged.append(deepcopy(candidate))
            continue

        key = (name, address)

        if key not in index_by_key:   # 이미 발견한 장소가 결과 목록의 몇 번째에 있는지 기억
            index_by_key[key] = len(merged)
            merged.append(deepcopy(candidate))
            continue

        existing = merged[index_by_key[key]]

        for field in ("discovered_by", "evidence"):
            for item in candidate[field]:
                if item not in existing[field]:
                    existing[field].append(deepcopy(item))

    return merged

def attach_follow_up_results(
    data: dict,
    follow_up_events: list[dict],
) -> dict:
    """추가 조사 기록을 같은 place_id의 후보에 연결합니다."""
    candidates = data.get("candidates", [])

    candidate_by_id = {
        candidate["name"]: candidate
        for candidate in candidates
        if candidate.get("name")
    }

    for event in follow_up_events:
        if event.get("type") != "response":
            continue

        response = event.get("response", {})
        place_id = response.get("place_id")

        if not place_id or place_id not in candidate_by_id:
            continue

        candidate = candidate_by_id[place_id]

        # 어떤 도구를 언제 사용했고, 몇회 사용했는지
        investigation_log = candidate.setdefault(
            "investigation_log",
            [],
        )

        investigation_log.append({
            "tool": event.get("tool"),
            "status": response.get("status"),
            "used": response.get("follow_up_used"),
            "remaining": response.get("follow_up_remaining"),
            "url": response.get("url"),
            "query": response.get("query"),
            "checked_on": response.get("retrieved_at"),
            "error": response.get("error"),
        })

        if response.get("status") == "success":
            for result in response.get("results", []):
                candidate.setdefault("follow_up_evidence", []).append({
                    "field": "additional_search_result",
                    "quote": result.get("summary"),
                    "source_url": result.get("url"),
                    "checked_on": response.get("retrieved_at"),
                }) #follow_up_evidence: 추가 검색에서 얻은 요약·URL·확인 시각

    return data

#최종 검토 상태를 기록하는 단계: 사람이 근거를 보고 직접 결정
def apply_review_decisions(
    data: dict,
    decisions: dict[str, str],
) -> dict:
    """사람이 정한 최종 수집 상태를 후보에 반영합니다."""
    valid_statuses = {"pending", "supported", "rejected"}

    for candidate in data["candidates"]:
        name = candidate["name"]

        if name not in decisions:
            continue

        status = decisions[name]

        if status not in valid_statuses:
            raise ValueError(f"허용되지 않은 상태입니다: {status}")

        candidate["collection_status"] = status

    return data

def save_candidates(data: dict, filename: str) -> str:
    """후보 목록의 기본 구조를 확인하고 JSON으로 저장합니다."""
    #isinstance(data, dict)는 “data가 딕셔너리인가?”를 확인
    if not isinstance(data, dict):
        raise ValueError("최상위 데이터는 객체여야 합니다.")

    candidates = data.get("candidates")

    if not isinstance(candidates, list):
        raise ValueError("candidates는 목록이어야 합니다.")

    # 각 후보에 필요한 항목 정하기/ 반드시 있어야 할 항목 이름들의 집합(set)
    required = {
        "name",
        "address",
        "discovered_by",
        "evidence",
        "collection_status",
    }

    for candidate in candidates:
        if not isinstance(candidate, dict):
            raise ValueError("각 후보는 객체여야 합니다.")

        #빠진 항목 찾기(필요한 항목 이름 − 현재 있는 항목 이름 = 빠진 항목 이름)
        missing = required - candidate.keys() 
        if missing:
            raise ValueError(f"후보에 필요한 항목이 없습니다: {missing}")

    output_path = Path(__file__).with_name(filename)

    with output_path.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)

    return str(output_path)

#저장된 9개 후보에서 추가 조사할 최대 5곳을 선정하는 기능
def select_review_candidates(
    candidates: list[dict],
    max_candidates: int = 5,
) -> dict:
    """S2~S5별 후보를 우선 확보하고 검토 대상 수를 제한합니다."""
    if max_candidates < 0:
        raise ValueError("max_candidates는 0 이상이어야 합니다.")

    selected_indices = []

    # 각 기준에서 아직 선택하지 않은 후보를 하나씩 선정
    for segment in ("S2", "S3", "S4", "S5"):
        if len(selected_indices) >= max_candidates:
            break

        for index, candidate in enumerate(candidates):
            if index in selected_indices:
                continue

            discovered = any(
                item["segment"] == segment
                for item in candidate["discovered_by"]
            ) # any()는 여러 True/False 중 하나라도 True가 있으면 True  
              #이 후보의 discovered_by 안에, 현재 찾고 있는 segment와 같은 기록이 하나라도 있는가?

            if discovered:
                selected_indices.append(index)
                break

    # 자리가 남으면 기존 입력 순서로 채움
    for index in range(len(candidates)):
        if len(selected_indices) >= max_candidates:
            break

        if index not in selected_indices:
            selected_indices.append(index)

    selected = [candidates[index] for index in selected_indices]
    unselected = [
        candidate
        for index, candidate in enumerate(candidates)
        if index not in selected_indices
    ]

    return {
        "selection_method": "segment_coverage_then_input_order",
        "max_candidates": max_candidates,
        "candidates": selected,
        "unselected_candidates": unselected,
        "unselected_reason": "이번 실행의 검토 후보 수 제한",
    }


if __name__ == "__main__":
    a_statuses = ["supported", "supported", "unknown"]
    b_statuses = ["contradicted", "unknown", "unknown"]
    a_summary = summarize_fit(a_statuses)
    b_summary = summarize_fit(b_statuses)

    print("A:", a_summary)
    print("B:", b_summary)

    candidates = [
        {"name": "B", "fit": b_summary},
        {"name": "A", "fit": a_summary},
    ]

    print(candidates)

    ranked = rank_candidates(candidates)

    print("정렬 결과", ranked)

     # 추가 조사로 B의 세 조건이 모두 충족된 것으로 확인됐다고 가정
    for candidate in candidates:
        if candidate["name"] == "B":
            candidate["fit"] = summarize_fit(
                ["supported", "supported", "supported"]
            )

    reranked = rank_candidates(candidates)
    print("추가 근거 반영 후:", reranked)

    output_path = Path(__file__).with_name("ranking_practice.json")

    with output_path.open("w", encoding="utf-8") as file:
        json.dump(
            {"data_type": "practice", "candidates": reranked},
            file,
            ensure_ascii=False,
            indent=2,
        )

    print("저장 위치:", output_path)

    # "r"은 읽기, json.load는 JSON을 Python 데이터로 바꾸는 기능
    with output_path.open("r", encoding="utf-8") as file:
        saved_data = json.load(file)

    print("파일에서 읽은 첫 후보:", saved_data["candidates"][0]["name"])

    #근거 담은 평가 기록 → 기존 집계 함수 연결
    assessments = [
        {
            "criterion": "여러 명이 함께 차를 마시는 경험",
            "status": "supported",
            "evidence": "4인용으로 팔고 있어서 여러명이 같이 마실 때 좋아요.",
            "source_url": "https://www.instagram.com/reel/DX-wdhnyKGG",
            "checked_on": "2026-09-11",
            "condition": "해당 생연꽃차 메뉴에 대한 설명",
        },
        {
            "criterion": "조용함",
            "status": "unknown",
            "evidence": None,
            "source_url": None,
            "checked_on": None,
            "condition": None,
        },
        {
            "criterion": "대화 가능성",
            "status": "unknown",
            "evidence": None,
            "source_url": None,
            "checked_on": None,
            "condition": None,
        }
    ]

    statuses = [item["status"] for item in assessments]
    print("지대방 S3 평가:", summarize_fit(statuses))

    place_candidate = {
        "name": "지대방",
        "segment": "S3",
        "collection_status": "pending",
        "assessments": assessments, #무엇을 보고 판단했는지 보존
        "fit": summarize_fit(statuses),#그 판단을 개수로 집계한 결과
    }

    print(place_candidate)

    candidate_path = Path(__file__).with_name("candidate_practice.json")

    with candidate_path.open("w", encoding="utf-8") as file:
        json.dump(
            {"data_type": "practice", "candidates": [place_candidate]},
            file,
            ensure_ascii=False,
            indent=2,
        )

        candidate_data = {
        "candidates": [
            {
                "name": "지대방",
                "address": "서울 종로구 인사동길 33 2F",
                "discovered_by": [
                    {
                        "segment": "S3",
                        "query": "인사동 대화하기 좋은 차 공간",
                    }
                ],
                "evidence": [
                    {
                        "field": "name",
                        "quote": "📌 지대방",
                        "source_url": "https://www.instagram.com/reel/DX-wdhnyKGG",
                    }
                ],
                "collection_status": "pending",
            }
        ]
    }

    saved_path = save_candidates(
        candidate_data,
        "validated_candidates_practice.json",
    )
    print("후보 저장 완료:", saved_path)