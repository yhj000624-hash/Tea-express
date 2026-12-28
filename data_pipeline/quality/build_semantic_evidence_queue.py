import csv

from pathlib import Path
from collections import Counter
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]

INPUT_PATH = (
    ROOT / "data" / "processed"
    / "semantic_review_batch_01.csv"
)

OUTPUT_PATH = (
    ROOT / "data" / "processed"
    / "semantic_evidence_queue.csv"
)

PUBLIC_DATA_DOMAINS = {
    "data.seoul.go.kr",
    "data.go.kr",
}

PUBLIC_INFORMATION_DOMAINS = {
    "english.visitkorea.or.kr",
    "korean.visitseoul.net",
}

POSSIBLE_OFFICIAL_DOMAINS = {
    "tscent-tea.com",
    "dongyangtea.com",
    "teahouseilji.com",
    "mencha.co.kr",
}

def classify_url(url):

    domain = urlsplit(url).hostname or ""

    domain = domain.lower().removeprefix("www.")

    if "???" in url:
        return "invalid_url", "P3"

    if domain in PUBLIC_DATA_DOMAINS:
        return "public_dataset", "P0"

    if domain in PUBLIC_INFORMATION_DOMAINS:
        return "public_information_page", "P1"

    if domain in POSSIBLE_OFFICIAL_DOMAINS:
        return "possible_official_website", "P1"

    return "third_party_website", "P2"

def main():

    if OUTPUT_PATH.exists():
        raise SystemExit("ERROR: Output already exists")

    with INPUT_PATH.open(
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as f:

        rows = list(csv.DictReader(f))

    results = []

    for row in rows:

        urls = [
            url.strip()
            for url in row["ai_evidence_urls"].split(";")
            if url.strip()
        ]

        for url in dict.fromkeys(urls):

            source_type, priority = classify_url(url)

            results.append({
                "tea_house_id": row["tea_house_id"],
                "name_ko": row["name_ko"],
                "district": row["district"],
                "road_address": row["road_address"],
                "candidate_priority": row["priority"],
                "ai_review_status": row["ai_review_status"],
                "ai_category": row["ai_category"],
                "evidence_url": url,
                "source_type_candidate": source_type,
                "evidence_priority": priority,
                "identity_status": "unverified",
                "tea_focus_status": "unverified",
                "storage_permission_status": "unverified",
                "human_review_status": "pending",
                "reviewed_on": "",
                "review_note": "",
            })

    results.sort(
        key=lambda row: (
            row["evidence_priority"],
            row["candidate_priority"],
            row["tea_house_id"],
        )
    )

    if not results:
        raise RuntimeError("No evidence records")

    with OUTPUT_PATH.open(
        "x",
        encoding="utf-8-sig",
        newline=""
    ) as f:

        writer = csv.DictWriter(
            f,
            fieldnames=list(results[0].keys())
        )

        writer.writeheader()
        writer.writerows(results)

    print("SEMANTIC EVIDENCE QUEUE")
    print("=" * 60)
    print("Candidate stores:", len(rows))
    print("Evidence links:", len(results))

    print("\nSOURCE TYPE DISTRIBUTION")

    for source_type, count in Counter(
        row["source_type_candidate"]
        for row in results
    ).most_common():

        print(source_type, ":", count)

    print("\nPRIORITY EVIDENCE")

    for row in results:

        if row["evidence_priority"] in {"P0", "P1"}:

            print(
                row["tea_house_id"],
                "|", row["name_ko"],
                "|", row["source_type_candidate"],
                "|", row["evidence_url"]
            )

    print("\nOutput:", OUTPUT_PATH)
    print("API requests: 0")
    print("Database modifications: None")

if __name__ == "__main__":
    main()