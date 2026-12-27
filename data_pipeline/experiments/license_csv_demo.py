import csv
from pathlib import Path

INPUT_PATH = Path(
    "data_pipeline/data/raw/seoul_rest_licenses.csv"
)

OUTPUT_PATH = Path(
    "data_pipeline/data/processed/seoul_tea_licenses.csv"
)

FIELDS = [
    "개방자치단체코드",
    "관리번호",
    "사업장명",
    "인허가일자",
    "영업상태명",
    "상세영업상태명",
    "폐업일자",
    "전화번호",
    "도로명주소",
    "지번주소",
    "업태구분명",
    "최종수정일자",
    "데이터갱신일자",
]

total_count = 0
invalid_encoding_count = 0
duplicate_count = 0
active_tea_count = 0

unique_records = {}

with INPUT_PATH.open(
    encoding="cp949",
    errors="surrogateescape",
    newline=""
) as file:

    reader = csv.DictReader(file)

    for row in reader:

        total_count += 1

        # 1. 인코딩 오류 검사
        if any(
            0xDC80 <= ord(char) <= 0xDCFF
            for value in row.values()
            for char in (value or "")
        ):
            invalid_encoding_count += 1
            continue

        # 2. 전통찻집 업종 필터링
        if row["업태구분명"].strip() != "전통찻집":
            continue

        # 3. 영업상태 필터링
        if row["영업상태명"].strip() != "영업/정상":
            continue

        active_tea_count += 1

        # 4. 복합 식별자 생성
        source_key = (
            row["개방자치단체코드"].strip(),
            row["관리번호"].strip()
        )

        if not all(source_key):
            raise ValueError("Missing license identifier")

        # 5. 필요한 필드 추출
        record = {
            field: row[field].strip()
            for field in FIELDS
        }

        # 6. 중복 레코드 검사
        if source_key in unique_records:

            if unique_records[source_key] != record:
                raise ValueError(
                    f"Conflicting license records: {source_key}"
                )

            duplicate_count += 1
            continue

        unique_records[source_key] = record

OUTPUT_PATH.parent.mkdir(
    parents=True,
    exist_ok=True
)

with OUTPUT_PATH.open(
    "w",
    encoding="utf-8-sig",
    newline=""
) as file:

    writer = csv.DictWriter(file, fieldnames=FIELDS)

    writer.writeheader()
    writer.writerows(unique_records.values())

print("=== License Data Summary ===")
print(f"Total records: {total_count}")
print(f"Encoding errors: {invalid_encoding_count}")
print(f"Active traditional tea houses: {active_tea_count}")
print(f"Duplicates removed: {duplicate_count}")
print(f"Unique candidates: {len(unique_records)}")
print(f"Saved to: {OUTPUT_PATH}")