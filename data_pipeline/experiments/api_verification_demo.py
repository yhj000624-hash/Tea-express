import csv
from datetime import datetime, timezone

from data_pipeline.collectors.kakao_collector import KakaoCollector
from data_pipeline.collectors.google_collector import GoogleCollector

from data_pipeline.preprocessing.normalizer import normalize_records
from data_pipeline.preprocessing.validator import validate_records
from data_pipeline.preprocessing.deduplicator import compare_records

# 1. 공공데이터에서 검증 대상 선택

with open(
    "data_pipeline/data/processed/sbiz_tea_candidates.csv",
    encoding="utf-8-sig",
    newline=""
) as file:

    records = list(csv.DictReader(file))

raw = next(
    row for row in records
    if row["상호명"] == "지대방"
)

collected_at = datetime.now(timezone.utc).isoformat()

reference = normalize_records(
    "sbiz_public_data",
    [raw],
    collected_at
)[0]

query = f"서울 종로구 {reference['source_name']}"

# 2. 외부 API 검색

for collector in [
    KakaoCollector(),
    GoogleCollector()
]:

    results = collector.collect(query)

    normalized = normalize_records(
        collector.provider,
        results,
        datetime.now(timezone.utc).isoformat()
    )

    valid, invalid = validate_records(normalized)

    # 3. 동일 매장 비교

    comparisons = [
        compare_records(reference, candidate)
        for candidate in valid
    ]

    matched = [
        result
        for result in comparisons
        if result["is_match"]
    ]

    print(f"\nProvider: {collector.provider}")
    print(f"Collected: {len(results)}")
    print(f"Valid: {len(valid)}")
    print(f"Invalid: {len(invalid)}")
    print(f"Matched: {len(matched)}")
    print(f"API requests: {collector.request_count}")

    print("\n--- Matching Diagnostics ---")

    for index, result in enumerate(comparisons, start=1):

        print(f"Candidate #{index}")
        print(f"Score: {result['score']}")
        print(f"Coverage: {result['coverage']}")
        print(f"Similarities: {result['similarities']}")
        print(f"Conflicts: {result['conflicts']}")
        print(f"Is match: {result['is_match']}")