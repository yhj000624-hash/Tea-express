
from tools import collected_sources
from orchestrator_source import attach_source_verification


def main():
    url = "https://example.com/test-tea-house"

    # 실제 API를 호출하지 않고 수집된 원문을 흉내 냅니다.
    collected_sources.clear()
    collected_sources[url] = [
        {
            "source_type": "page_content",
            "content": "방문객은 조용한 좌석에서 전통차를 마실 수 있습니다.",
        }
    ]

    evaluation_result = {
        "candidates": [
            {
                "name": "테스트 찻집",
                "address": "테스트 주소",
                "evaluations": [
                    {
                        "criterion": "rest",
                        "quote": "조용한 좌석에서 전통차를 마실 수 있습니다.",
                        "source_url": url,
                    },
                    {
                        "criterion": "conversation_company",
                        "quote": "영어 가이드가 제공됩니다.",
                        "source_url": url,
                    },
                    {
                        "criterion": "tea_expertise",
                        "quote": "전문적인 차 교육을 제공합니다.",
                        "source_url": "https://example.com/unknown",
                    },
                ],
            }
        ]
    }

    result = attach_source_verification(evaluation_result)
    evaluations = result["candidates"][0]["evaluations"]

    assert evaluations[0]["source_verification_status"] == "verified"
    assert evaluations[1]["source_verification_status"] == "mismatch"
    assert evaluations[2]["source_verification_status"] == "not_checked"

    print("[PASS] Matching quotation -> verified")
    print("[PASS] Incorrect quotation -> mismatch")
    print("[PASS] Uncollected source -> not_checked")
    print("\n[ALL SOURCE VERIFICATION TESTS PASSED]")

    collected_sources.clear()


if __name__ == "__main__":
    main()
