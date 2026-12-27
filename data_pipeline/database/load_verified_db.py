import csv
from datetime import datetime, timezone
from uuid import uuid4

from data_pipeline.database.db_manager import (
    BASE_DIR,
    connect_db,
    initialize_db,
    save_fused_record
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

DATA_DIR = BASE_DIR / "data" / "processed"

CANDIDATE_CSV = DATA_DIR / "sbiz_tea_candidates.csv"
REVIEW_CSV = DATA_DIR / "sbiz_tea_review.csv"

VERIFIED_DB = (
    BASE_DIR / "database" / "tea_express_verified.db"
)

# Prevent accidental overwrite
if VERIFIED_DB.exists():
    raise FileExistsError(
        f"Database already exists: {VERIFIED_DB}"
    )

# 1. Load semantic review results

with REVIEW_CSV.open(
    encoding="utf-8-sig",
    newline=""
) as file:

    approved = {
        row["source_place_id"]: row
        for row in csv.DictReader(file)
        if row["review_status"] == "confirmed"
    }

# 2. Select confirmed raw records

with CANDIDATE_CSV.open(
    encoding="utf-8-sig",
    newline=""
) as file:

    selected = [
        row for row in csv.DictReader(file)
        if row["상가업소번호"] in approved
    ]

selected_ids = {
    row["상가업소번호"]
    for row in selected
}

if not approved or selected_ids != set(approved):
    raise ValueError("Approved records are missing.")

print(f"Confirmed records: {len(selected)}")

# 3. Normalization and validation

timestamp = datetime.now(timezone.utc).isoformat()

normalized = normalize_records(
    "sbiz_public_data",
    selected,
    timestamp
)

valid, invalid = validate_records(normalized)

if invalid:
    raise ValueError("Invalid confirmed records found.")

fused = fuse_records(valid)

# 4. Initialize verified database

initialize_db(VERIFIED_DB)

conn = connect_db(VERIFIED_DB)
run_id = str(uuid4())

try:

    conn.execute("BEGIN IMMEDIATE")

    for record in fused:

        source_id = record["sources"][0]["source_place_id"]
        review = approved[source_id]

        # Verify that the reviewed identity has not changed
        source = record["sources"][0]

        if (
            source["source_name"] != review["name"]
            or source["source_address"] != review["address"]
        ):
            raise ValueError("Reviewed identity mismatch.")

        # Save canonical and provider records
        tea_house_id = save_fused_record(
            conn,
            record,
            search_keyword="tea house",
            search_region="Jongno-gu, Seoul",
            run_id=run_id,
            collection_method="csv_import"
        )

        # Store verified category
        conn.execute(
            """
            UPDATE tea_houses
            SET category = ?
            WHERE tea_house_id = ?
            """,
            (
                review["category"],
                tea_house_id
            )
        )

        # Classify the evidence source
        evidence_url = review["evidence_url"]

        source_type = (
            "official_website"
            if evidence_url.startswith(
                "https://www.osulloc.com/"
            )
            else "third_party_website"
        )

        # Store classification evidence
        conn.execute(
            """
            INSERT INTO detail_evidence (
                tea_house_id,
                field_name,
                observed_value,
                source_type,
                source_url,
                reference_note,
                checked_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                tea_house_id,
                "category",
                review["category"],
                source_type,
                evidence_url,
                (
                    f"Semantic review date: {review['reviewed_on']}. "
                    "Checked_at records the local import verification time."
                ),
                timestamp
            )
        )

    conn.commit()

    print("\nVerified database created successfully.")
    print(f"Saved records: {len(fused)}")
    print(f"Database: {VERIFIED_DB}")

except Exception:
    conn.rollback()
    raise

finally:
    conn.close()