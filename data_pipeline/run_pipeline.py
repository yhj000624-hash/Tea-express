import argparse #	터미널 실행 옵션 처리
import csv
import time # 	Pipeline 실행 시간 측정

from pathlib import Path
from datetime import datetime, timezone # 	UTC 수집 시각 기록
from uuid import uuid4 # 	실행별 고유 Run ID 생성

from data_pipeline.collectors.kakao_collector import (
    KakaoCollector
)

from data_pipeline.collectors.google_collector import (
    GoogleCollector
)

from data_pipeline.preprocessing.normalizer import (
    normalize_records
)

from data_pipeline.preprocessing.validator import (
    validate_records
)

from data_pipeline.preprocessing.data_fusion import (
    fuse_records
)

from data_pipeline.database.db_manager import (
    BASE_DIR,
    initialize_db,
    save_fused_records
)

DEMO_DB_PATH = (
    BASE_DIR / "database" / "tea_express_demo.db"
)

PUBLIC_CSV_PATH = (
    BASE_DIR / "data" / "processed"
    / "sbiz_tea_candidates.csv"
)

CANDIDATE_DB_PATH = (
    BASE_DIR / "database"
    / "tea_express_candidates.db"
)

# =====================================================
# Synthetic Data
# =====================================================

def get_demo_data():

    return {
        "kakao_map": [
            {
                "id": "K001",
                "place_name": "가상찻집",
                "road_address_name": "서울 종로구 가상길 10",
                "x": "126.98",
                "y": "37.57",
                "phone": "02-0000-0000",
                "category_name": "찻집"
            },
            {
                "id": "K002",
                "place_name": "가상다원",
                "road_address_name": "서울 종로구 가상길 20",
                "x": "126.99",
                "y": "37.58",
                "phone": "",
                "category_name": "전통찻집"
            }
        ],

        "google_maps": [
            {
                "id": "G001",
                "displayName": {
                    "text": "가상 찻집"
                },
                "formattedAddress": "서울 종로구 가상길 10",
                "location": {
                    "latitude": 37.57,
                    "longitude": 126.98
                },
                "businessStatus": "OPERATIONAL"
            }
        ]
    }

# =====================================================
# Live Collection
# =====================================================

def collect_live_data(query):

    collectors = [
        KakaoCollector(),
        GoogleCollector()
    ]

    collected_data = {}

    for collector in collectors:

        print(
            f"\nCollecting from {collector.provider}..."
        )

        records = collector.collect(query)

        collected_data[collector.provider] = records

        print(f"Collected: {len(records)}")

        print(
            f"API requests: {collector.request_count}"
        )

    return collected_data

# =====================================================
# Public Data Collection
# =====================================================

def collect_public_data(csv_path=PUBLIC_CSV_PATH):

    with Path(csv_path).open(
        encoding="utf-8-sig",
        newline=""
    ) as file:

        records = list(csv.DictReader(file))

    print(f"\nPublic data collected: {len(records)}")

    return {
        "sbiz_public_data": records
    }

# =====================================================
# Preprocessing
# =====================================================

def preprocess_data(collected_data, collected_at):

    all_valid_records = []

    for provider, raw_records in collected_data.items():

        normalized = normalize_records(
            provider,
            raw_records,
            collected_at
        )

        valid, invalid = validate_records(
            normalized
        )

        all_valid_records.extend(valid)

        print(f"\nProvider: {provider}")
        print(f"Raw records: {len(raw_records)}")
        print(f"Normalized: {len(normalized)}")
        print(f"Valid: {len(valid)}")
        print(f"Invalid: {len(invalid)}")

    return all_valid_records

# =====================================================
# Pipeline Orchestrator
# =====================================================

def run_pipeline(
    mode,
    region,
    keyword,
    *,
    db_path=None,
    csv_path=None
):

    if csv_path is not None and mode != "public_data":
        raise ValueError(
            "Custom CSV is only supported in public_data mode."
        )

    if csv_path is not None and db_path is None:
        raise ValueError(
            "Specify a database path for the custom CSV."
        )

    if db_path is None:
        db_path = (
            CANDIDATE_DB_PATH
            if mode == "public_data"
            else DEMO_DB_PATH
        )

    start_time = time.perf_counter()

    run_id = str(uuid4())

    query = f"{region} {keyword}"

    print("=" * 50)
    print("Tea-Express Data Pipeline")
    print("=" * 50)

    print(f"Run ID: {run_id}")
    print(f"Mode: {mode}")
    print(f"Query: {query}")

    # 1. Extraction

    if mode == "demo":

        collected_data = get_demo_data()

    elif mode == "live":

        collected_data = collect_live_data(query)

    elif mode == "public_data":

        collected_data = collect_public_data(
            csv_path or PUBLIC_CSV_PATH
        )

    else:

        raise ValueError(f"Unsupported mode: {mode}")

    collected_at = datetime.now(
        timezone.utc
    ).isoformat()

    raw_count = sum(
        len(records)
        for records in collected_data.values()
    )

    # 2. Normalization and Validation

    valid_records = preprocess_data(
        collected_data,
        collected_at
    )

    # 3. Data Fusion and Loading

    if mode in ("demo", "public_data"):

        fused_records = fuse_records(valid_records)

        initialize_db(db_path)

        saved_ids = save_fused_records(
            records=fused_records,
            search_keyword=keyword,
            search_region=region,
            run_id=run_id,
            db_path=db_path,
            collection_method=(
            "csv_import"
            if mode == "public_data"
            else "manual"
        )
        )

        print("\n--- Fusion Results ---")

        print(
            f"Before fusion: {len(valid_records)}"
        )

        print(
            f"After fusion: {len(fused_records)}"
        )

        print(f"Saved records: {len(saved_ids)}")

        print(f"Database: {db_path}")

    else:

        print("\nLive collection completed.")

        print(
            "Cross-provider fusion and persistent "
            "storage are disabled in live mode."
        )

    # 4. Execution Summary

    elapsed_time = (
        time.perf_counter() - start_time
    )

    print("\n" + "=" * 50)
    print("Pipeline Summary")
    print("=" * 50)

    print(f"Run ID: {run_id}")
    print(f"Raw records: {raw_count}")
    print(f"Valid records: {len(valid_records)}")

    print(
        f"Invalid records: "
        f"{raw_count - len(valid_records)}"
    )

    print(f"Execution time: {elapsed_time:.3f}s")

    print("Status: completed")

# =====================================================
# Command Line Interface
# =====================================================

def main():

    parser = argparse.ArgumentParser(
        description="Tea-Express Data Pipeline"
    )

    parser.add_argument(
        "--mode",
        choices=["demo", "live", "public_data"],
        default="demo"
    )

    parser.add_argument(
        "--region",
        default="서울 종로구"
    )

    parser.add_argument(
        "--keyword",
        default="찻집"
    )

    parser.add_argument(
        "--csv-path",
        type=Path,
        default=None
    )

    parser.add_argument(
        "--db-path",
        type=Path,
        default=None
    )

    args = parser.parse_args()

    run_pipeline(
        mode=args.mode,
        region=args.region,
        keyword=args.keyword,
        csv_path=args.csv_path,
        db_path=args.db_path
    )

if __name__ == "__main__":

    main()