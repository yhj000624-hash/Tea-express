from tools import collected_sources, verify_source_quote

# 기존 수집 기록을 건드리지 않도록 백업
backup = collected_sources.copy()

try:
    collected_sources.clear()

    url = "https://example.com/tea"

    collected_sources[url] = [
        {
            "source_type": "search_summary",
            "content": "한국 전통차를 체험할 수 있습니다.",
        }
    ]

    # 검색 요약에만 있는 경우
    result = verify_source_quote(
        url,
        "한국 전통차를 체험할 수 있습니다.",
    )
    assert result["source_verification_status"] == "summary_only"

    # 실제 페이지 본문을 추가
    collected_sources[url].append({
        "source_type": "page_content",
        "content": "한국 전통차를 체험할 수 있습니다.",
    })

    # 본문에 인용문이 있는 경우
    result = verify_source_quote(
        url,
        "한국 전통차를 체험할 수 있습니다.",
    )
    assert result["source_verification_status"] == "verified"

    # 본문에 인용문이 없는 경우
    result = verify_source_quote(
        url,
        "영어 다도 수업을 제공합니다.",
    )
    assert result["source_verification_status"] == "mismatch"

    print("출처 검증 테스트 통과!")

finally:
    collected_sources.clear()
    collected_sources.update(backup)