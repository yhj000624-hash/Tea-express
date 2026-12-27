import csv
from collections import Counter
from pathlib import Path

INPUT_PATH = Path(
    "data_pipeline/data/processed/sbiz_tea_candidates.csv"
)

OUTPUT_PATH = Path(
    "data_pipeline/data/processed/sbiz_tea_review.csv"
)

# 초기 검증 결과
REVIEWS = {
    "지대방": (
        "confirmed",
        "traditional_tea_house",
        "인사동길 33",
        "https://korean.visitseoul.net/attractions/지대방/KOP013751"
    ),
    "차마시는뜰": (
        "confirmed",
        "traditional_tea_house",
        "북촌로11나길 26",
        "https://korean.visitseoul.net/restaurants/Cha-teul/KOP139gfg"
    ),
    "전통다원": (
        "confirmed",
        "traditional_tea_house",
        "인사동10길 11-4",
        "https://english.visitkorea.or.kr/svc/contents/contentsView.do?vcontsId=75508"
    ),
    "옛찻집": (
        "confirmed",
        "traditional_tea_house",
        "인사동길 33-1",
        "https://english.visitkorea.or.kr/svc/contents/contentsView.do?vcontsId=90813"
    ),
    "오설록티하우스북촌점": (
        "confirmed",
        "tea_house",
        "북촌로 45",
        "https://www.osulloc.com/kr/ko/store-introduction/312"
    ),
    "오설록현대미술관점": (
        "confirmed",
        "tea_house",
        "삼청로 30",
        "https://www.osulloc.com/kr/ko/store-introduction/mmca"
    ),
    "월하보이": (
        "confirmed",
        "tea_experience_venue",
        "북촌로5길 26",
        "https://korean.visitseoul.net/entertainment/whtea-seoul/KOP3elqxf"
    ),
    "나무새찻집": (
        "provisional",
        "traditional_tea_house",
        "인사동길 47-9",
        "https://www.diningcode.com/profile.php?rid=sjXp9OOufhkV"
    ),
    "도채비도반한찻집": (
        "provisional",
        "traditional_tea_house",
        "인사동길 45",
        "https://www.diningcode.com/profile.php?rid=LA0xEvsKFyht"
    ),
    "즐거운찻집": (
        "provisional",
        "traditional_tea_house",
        "인사동길 55-2",
        "https://www.diningcode.com/profile.php?rid=moldEvnm4JN9"
    )
}

review_records = []

with INPUT_PATH.open(
    encoding="utf-8-sig",
    newline=""
) as file:

    for row in csv.DictReader(file):

        name = row["상호명"]
        address = row["도로명주소"]

        status = "pending"
        category = "unknown"
        evidence_url = ""
        review_note = ""
        reviewed_on = ""

        review = REVIEWS.get(name)

        if review:
            if address.endswith(review[2]):
                status = review[0]
                category = review[1]
                evidence_url = review[3]
                reviewed_on = "2026-12-27"

            else:
                review_note = "Address mismatch"

        if name == "월하보이" and status == "confirmed":
            review_note = "Current operating status requires verification"

        review_records.append({
            "source_place_id": row["상가업소번호"],
            "name": name,
            "address": address,
            "review_status": status,
            "category": category,
            "evidence_url": evidence_url,
            "reviewed_on": reviewed_on,
            "review_note": review_note
        })

with OUTPUT_PATH.open(
    "x",
    encoding="utf-8-sig",
    newline=""
) as file:

    writer = csv.DictWriter(
        file,
        fieldnames=review_records[0].keys()
    )

    writer.writeheader()
    writer.writerows(review_records)

summary = Counter(
    row["review_status"]
    for row in review_records
)

print("=== Semantic Review Summary ===")

for status in ["confirmed", "provisional", "pending"]:
    print(f"{status}: {summary[status]}")

print(f"Total: {len(review_records)}")
print(f"Saved to: {OUTPUT_PATH}")