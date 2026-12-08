from copy import deepcopy
from datetime import datetime, timezone
from urllib.parse import urlencode


def find_retrieved_at(candidate, source, searches):
    """실제 수집 기록이 있을 때만 자료 조회 시각을 가져옵니다."""
    times = []
    url = source["source_url"]
    content = source["content"]

    # 최초 검색 기록
    for search in searches:
        response = search.get("response", {})
        if response.get("status") != "success":
            continue

        for item in response.get("results", []):
            summary = item.get("summary")
            if (
                item.get("url") == url
                and isinstance(summary, str)
                and summary.strip()
                and summary in content
            ):
                timestamp = response.get("retrieved_at")
                if isinstance(timestamp, str):
                    times.append(timestamp)

    # 추가 검색·페이지 조회 기록
    for record in candidate.get("investigation_log", []):
        response = record.get("response", {})
        if response.get("status") != "success":
            continue

        matching_page = (
            response.get("url") == url
            and response.get("content") == content
        )
        matching_search = any(
            item.get("url") == url
            and item.get("summary") == content
            for item in response.get("results", [])
        )

        if matching_page or matching_search:
            timestamp = record.get("received_at")
            if isinstance(timestamp, str):
                times.append(timestamp)

    return max(times) if times else None


def attach_visit_info(data, searches=None):
    """평가·순위를 유지하면서 영업시간 안내와 지도 검색 링크를 붙입니다."""
    result = deepcopy(data)
    searches = searches or []

    for candidate in result["candidates"]:
        sources = {
            source["source_id"]: source
            for source in candidate.get("raw_sources", [])
        }
        reports = []

        for check in candidate.get("quality_checks", []):
            hours = check.get("opening_hours")

            # 이전 저장 파일에 항목이 없어도 정상 처리
            if hours is None:
                continue

            # 장소와 지역을 확인한 자료만 사용
            if (
                check.get("place_match") != "matched"
                or check.get("region_match") != "matched"
            ):
                continue

            if not isinstance(hours, dict):
                raise ValueError("opening_hours는 객체 또는 null이어야 합니다.")

            source = sources.get(check.get("source_id"))
            if source is None:
                raise ValueError("영업시간의 원본 자료가 없습니다.")

            # 시간표와 공식 안내 근거가 실제 원문에 있는지 검사
            for field in ("text", "official_source_quote"):
                value = hours.get(field)
                if (
                    not isinstance(value, str)
                    or not value.strip()
                    or value not in source["content"]
                ):
                    raise ValueError(f"영업시간 원본에 없는 인용: {field}")

            report = {
                "text": hours["text"],
                "source_url": source["source_url"],
                "official_source_quote": hours["official_source_quote"],
                "published_on": check.get("published_on"),
                "retrieved_at": find_retrieved_at(
                    candidate, source, searches
                ),
                "current_schedule_verified": False,
            }

            if report not in reports:
                reports.append(report)

        # 주소가 없으면 검색 경로의 지역명을 검색 보조어로 사용
        regions = " ".join(dict.fromkeys(
            item["region"]
            for item in candidate.get("discovered_by", [])
            if isinstance(item.get("region"), str)
        ))
        location = candidate.get("address") or regions
        query = f"{candidate['name']} {location}".strip()

        candidate["visit_info"] = {
            "opening_hours": reports or None,
            "map_search": {
                "provider": "google_maps",
                "kind": "search",
                "label": "지도에서 검색",
                "url": "https://www.google.com/maps/search/?" + urlencode({
                    "api": 1,
                    "query": query,
                }),
            },
        }

    result["visit_info_processed_at"] = datetime.now(
        timezone.utc
    ).isoformat()
    return result