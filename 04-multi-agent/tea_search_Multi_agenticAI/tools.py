import os
from datetime import datetime, timezone

from tavily import TavilyClient
from tavily.errors import BadRequestError
from reviewer import review_evaluations, validate_review_result

from orchestrator_tool_budget import (
    budgeted_search,
    budgeted_page_read,
)

# 현재 실행에서 수집한 검색 요약과 페이지 원문
collected_sources = {}


def save_source(
    url: str,
    content: str,
    source_type: str,
    published_on: str | None = None,
    event_period: str | None = None,
):
    """수집한 출처와 날짜 정보를 기록합니다."""

    if not isinstance(url, str) or not url.strip():
        return

    if not isinstance(content, str) or not content.strip():
        return

    collected_sources.setdefault(url, []).append({
        "source_type": source_type,
        "content": content,
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "published_on": published_on,
        "event_period": event_period,
    })

@budgeted_search
def search_places(query: str) -> dict:
    """검색어를 받아 웹을 검색하고 관련 결과를 반환합니다."""

    if not isinstance(query, str) or not query.strip():
        return {
            "query": query,
            "status": "error",
            "error": "검색어는 비어 있지 않은 문자열이어야 합니다.",
            "results": [],
        }

    client = TavilyClient(
        api_key=os.environ["TAVILY_API_KEY"]
    )

    try:
        response = client.search(
            query=query,
            search_depth="basic",
            max_results=3,
        )

        results = []

        for item in response.get("results", []):
            results.append({
                "title": item.get("title"),
                "url": item.get("url"),
                "summary": item.get("content"),
            })

            save_source(
                url=item.get("url"),
                content=item.get("content"),
                source_type="search_summary",
                published_on=item.get("published_date"),
            )

        return {
            "query": query,
            "status": "success",
            "retrieved_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "results": results,
        }

    except BadRequestError as e:
        return {
            "query": query,
            "status": "error",
            "retrieved_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "error": str(e),
            "results": [],
        }

@budgeted_page_read
def read_page(url: str) -> dict:
    """특정 URL의 페이지 내용을 가져옵니다."""

    client = TavilyClient(
        api_key=os.environ["TAVILY_API_KEY"]
    )


    if not isinstance(url, str) or not url.strip():
        return {
            "status": "error",
            "url": url,
            "attempted_at": datetime.now(timezone.utc).isoformat(),
            "retrieved_at": None,
            "error": "URL은 비어 있지 않은 문자열이어야 합니다.",
            "content": None,
        }

    attempted_at = datetime.now(
        timezone.utc
    ).isoformat()

    try:
        response = client.extract(
            urls=[url]
        )

        results = response.get("results", [])

        if not results:
            return {
                "status": "error",
                "url": url,
                "attempted_at": attempted_at,
                "retrieved_at": None,
                "error": "페이지 내용을 가져오지 못했습니다.",
                "content": None,
            }

        item = next(
            (r for r in results if r.get("url") == url),
            None,
        )

        if item is None:
            return {
                "status": "error",
                "url": url,
                "attempted_at": attempted_at,
                "retrieved_at": None,
                "error": "요청한 URL의 추출 결과가 없습니다.",
                "content": None,
            }

        content = item.get("raw_content")

        if not isinstance(content, str) or not content.strip():
            return {
                "status": "error",
                "url": url,
                "attempted_at": attempted_at,
                "retrieved_at": None,
                "error": "페이지 원문이 비어 있습니다.",
                "content": None,
            }

        save_source(
            url=url,
            content=content,
            source_type="page_content",
        )

        return {
            "status": "success",
            "url": url,
            "attempted_at": attempted_at,
            "retrieved_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "error": None,
            "content": content,
        }

    except Exception as e:
        return {
            "status": "error",
            "url": url,
            "attempted_at": attempted_at,
            "retrieved_at": None,
            "error": str(e),
            "content": None,
        }

def review_evidence(review_items: list[dict]) -> dict:
    """평가 근거를 Reviewer에게 전달하고 결과를 검증합니다."""

    if not isinstance(review_items, list) or not review_items:
        return {
            "status": "error",
            "error": "review_items must be a nonempty list",
            "reviews": [],
        }

    try:
        normalized_items = []

        for index, item in enumerate(review_items):
            if not isinstance(item, dict):
                raise ValueError(
                    f"review_items[{index}] must be an object"
                )

            normalized_item = item.copy()

            normalized_item.setdefault("quote", None)
            normalized_item.setdefault("source_url", None)

            if normalized_item.get("status") == "supported":
                if not normalized_item.get("quote"):
                    raise ValueError(
                        f"review_items[{index}] supported but missing quote"
                    )

                if not normalized_item.get("source_url"):
                    raise ValueError(
                        f"review_items[{index}] supported but missing source_url"
                    )

            normalized_items.append(normalized_item)

        review_result = review_evaluations(normalized_items)

        errors = validate_review_result(
            normalized_items,
            review_result,
        )

        if errors:
            return {
                "status": "error",
                "error": "Reviewer response validation failed",
                "errors": errors,
                "reviews": [],
            }

        return {
            "status": "success",
            "reviews": review_result["reviews"],
        }

    except Exception as e:
        return {
            "status": "error",
            "error": str(e),
            "reviews": [],
        }


def verify_source_quote(source_url: str, quote: str) -> dict:
    """수집한 출처에서 인용문의 일치 여부를 확인합니다."""

    if not isinstance(source_url, str) or not source_url.strip():
        return {"source_verification_status": "no_source"}

    if not isinstance(quote, str) or not quote.strip():
        return {"source_verification_status": "no_quote"}

    sources = collected_sources.get(source_url, [])

    page_contents = [
        item["content"]
        for item in sources
        if item.get("source_type") == "page_content"
        and isinstance(item.get("content"), str)
    ]

    search_summaries = [
        item["content"]
        for item in sources
        if item.get("source_type") == "search_summary"
        and isinstance(item.get("content"), str)
    ]

    if any(quote in content for content in page_contents):
        status = "verified"

    elif page_contents:
        status = "mismatch"

    elif any(quote in content for content in search_summaries):
        status = "summary_only"

    elif search_summaries:
        status = "summary_unmatched"

    else:
        status = "not_checked"

    return {"source_verification_status": status}