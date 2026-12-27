import csv
from pathlib import Path

DATA_DIR = Path("data_pipeline/data/processed")

OUTPUT_PATH = DATA_DIR / "sbiz_tea_candidates_seoul.csv"

files = sorted(
    DATA_DIR.glob("sbiz_tea_candidates_*구.csv")
)

if len(files) != 25:
    raise ValueError(f"Expected 25 files, found {len(files)}")

unique_records = {}
fieldnames = None
total_count = 0

for path in files:

    with path.open(encoding="utf-8-sig", newline="") as file:

        reader = csv.DictReader(file)
        rows = list(reader)

        if fieldnames is None:
            fieldnames = reader.fieldnames

        elif fieldnames != reader.fieldnames:
            raise ValueError(f"CSV schema mismatch: {path}")

        total_count += len(rows)

        print(f"{path.stem}: {len(rows)}")

        for row in rows:
            place_id = row["상가업소번호"]
            unique_records[place_id] = row

with OUTPUT_PATH.open(
    "w",
    encoding="utf-8-sig",
    newline=""
) as file:

    writer = csv.DictWriter(file, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(unique_records.values())

print("\n=== Merge Summary ===")
print(f"District files: {len(files)}")
print(f"Total records: {total_count}")
print(f"Unique records: {len(unique_records)}")
print(f"Duplicates removed: {total_count - len(unique_records)}")
print(f"Saved to: {OUTPUT_PATH}")