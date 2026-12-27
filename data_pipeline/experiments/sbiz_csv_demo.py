import argparse
import csv
from pathlib import Path

INPUT_PATH = Path(
    "data_pipeline/data/raw/sbiz_seoul.csv"
)

EXCLUSION_PATH = Path(
    "data_pipeline/data/processed/sbiz_exclusions.csv"
)

parser = argparse.ArgumentParser(
    description="Collect tea house candidates by district"
)

parser.add_argument(
    "--district",
    type=str,
    required=True
)

args = parser.parse_args()

TARGET_DISTRICT = args.district

OUTPUT_PATH = Path(
    f"data_pipeline/data/processed/"
    f"sbiz_tea_candidates_{TARGET_DISTRICT}.csv"
)

TEA_KEYWORDS = [
    "찻집", "전통차", "티하우스", "티룸",
    "다원", "다실", "보이차", "오설록",
    "차마시는뜰", "지대방", "월하보이",
    "tea house", "tea room", "teahouse", "tearoom",
]

ALLOWED_MAJOR_CATEGORIES = {
    "I2",  # 음식
    "G2",  # 소매
}

EXCLUDED_KEYWORDS = [
    "뷰티",
    "파티룸",
    "원룸",
    "고시원",
    "옷수선",
    "세무",
    "학원",
    "케이터링",
]

EXCLUDED_MIDDLE_CATEGORIES = {
    "I211",  # 주점
}

EXCLUDED_PLACE_IDS = set()

with EXCLUSION_PATH.open(
    encoding="utf-8-sig",
    newline=""
) as file:

    reader = csv.DictReader(file)

    for row in reader:
        if row["review_status"] in (
            "rejected",
            "exclude_suggested"
        ):
            EXCLUDED_PLACE_IDS.add(
                row["source_place_id"]
            )

print(f"Loaded exclusions: {len(EXCLUDED_PLACE_IDS)}")

candidates = []

with INPUT_PATH.open(
    encoding="utf-8-sig",
    newline=""
) as file:

    reader = csv.DictReader(file)

    for row in reader:

        if row["시군구명"] != TARGET_DISTRICT:
            continue

        if row["시군구명"] != TARGET_DISTRICT:
            continue

        # Exclusion List 검사
        if row["상가업소번호"] in EXCLUDED_PLACE_IDS:
            continue

        name = row["상호명"].casefold()

        # 1. 업종 대분류 검사
        if row["상권업종대분류코드"] not in ALLOWED_MAJOR_CATEGORIES:
            continue

        # 2. 제외 업종 검사
        if row["상권업종중분류코드"] in EXCLUDED_MIDDLE_CATEGORIES:
            continue

        # 3. 제외 키워드 검사
        if any(keyword in name for keyword in EXCLUDED_KEYWORDS):
            continue

        # 4. 찻집 관련 키워드 검사
        if any(keyword in name for keyword in TEA_KEYWORDS):
            candidates.append(row)

    fieldnames = reader.fieldnames

OUTPUT_PATH.parent.mkdir(
    parents=True,
    exist_ok=True
)

with OUTPUT_PATH.open(
    "w",
    encoding="utf-8-sig",
    newline=""
) as file:

    writer = csv.DictWriter(
        file,
        fieldnames=fieldnames
    )

    writer.writeheader()
    writer.writerows(candidates)

for row in candidates:
    print(
        row["상호명"],
        row["상권업종소분류명"],
        row["법정동명"],
        sep=" | "
    )

print(f"\nTotal candidates: {len(candidates)}")
print(f"Saved to: {OUTPUT_PATH}")