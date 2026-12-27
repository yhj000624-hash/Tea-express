"""Build a new candidate database from two public datasets and reviewed links.

No map API calls; the candidate linkage does not certify genuine tea houses.
An explicit --approve-proposed-links flag is needed before writing.
"""

import argparse
import csv
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from data_pipeline.database.db_manager import connect_db, initialize_db, save_fused_record
from data_pipeline.experiments.license_matching_demo import compare_sources
from data_pipeline.preprocessing.data_fusion import fuse_group
from data_pipeline.preprocessing.normalizer import normalize_records
from data_pipeline.preprocessing.validator import validate_records

DATA = Path("data_pipeline/data/processed")
DEFAULT_DB = Path("data_pipeline/database/tea_express_integrated_candidates.db")


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def normalize_by_id(provider, rows, timestamp):
    valid, invalid = validate_records(normalize_records(provider, rows, timestamp))
    if invalid:
        raise ValueError(f"{provider}: {len(invalid)} invalid records")
    index = {r["source_place_id"]: r for r in valid}
    if len(index) != len(valid):
        raise ValueError(f"{provider}: duplicate IDs")
    return index


def build_groups(sbiz_raw, license_raw, decisions, timestamp):
    # Recompute exact candidate pairs to reject stale or unrelated decisions.
    diagnostics = compare_sources(sbiz_raw, license_raw)
    eligible = {
        (r["sbiz_id"], r["license_id"])
        for r in diagnostics if r["status"] == "exact_unique_candidate"
    }
    decision_keys = set()
    links = {}
    linked_license_ids = set()
    for row in decisions:
        key = (row["sbiz_id"], row["license_id"])
        if key in decision_keys:
            raise ValueError(f"Duplicate decision: {key}")
        decision_keys.add(key)
        if row["decision"] == "hold":
            continue
        if row["decision"] != "proposed":
            raise ValueError(f"Unexpected decision: {row['decision']}")
        if key not in eligible:
            raise ValueError(f"Link no longer qualifies as an exact candidate: {key}")
        a, b = key
        if a in links or b in linked_license_ids:
            raise ValueError(f"Non-unique link: {key}")
        links[a] = b
        linked_license_ids.add(b)

    sbiz = normalize_by_id("sbiz_public_data", sbiz_raw, timestamp)
    licenses = normalize_by_id("seoul_license", license_raw, timestamp)
    groups = []
    for sid, source in sbiz.items():
        group = [source]
        if sid in links:
            group.append(licenses[links[sid]])
        groups.append(group)
    groups.extend([source] for lid, source in licenses.items() if lid not in linked_license_ids)
    if sum(map(len, groups)) != len(sbiz) + len(licenses):
        raise ValueError("Source accounting mismatch")
    return groups, len(sbiz), len(licenses), len(links)


def save_license_evidence(conn, tea_id, source, linked, timestamp):
    row = conn.execute(
        """SELECT source_record_id FROM place_sources
           WHERE tea_house_id = ? AND provider = ? AND source_place_id = ?""",
        (tea_id, source["provider"], source["source_place_id"]),
    ).fetchone()
    if row is None:
        raise ValueError("Missing linked license source")

    status = source.get("source_license_status")
    if not status:
        raise ValueError("Missing administrative license status")

    note = (
        "Administrative license status; not a verified current operating status. "
        + ("Provisional candidate cross-source link accepted for this run."
           if linked else "Unlinked license candidate.")
    )
    conn.execute(
        """INSERT INTO detail_evidence (
               tea_house_id, source_record_id, field_name, observed_value,
               source_type, source_url, reference_note, checked_at
           ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (tea_id, row["source_record_id"], "license_business_status", status,
         "seoul_license", source["source_url"], note, timestamp),
    )


def build_database(target, groups, timestamp, expected_sources, expected_licenses):
    # A fresh snapshot avoids stale records; the original DB is never overwritten.
    if target.exists():
        raise FileExistsError(f"Choose a new DB path or back up this file: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    run_id = str(uuid4())

    # Stage in a temporary directory on the same filesystem.
    # Publish only after the load and all checks succeed.
    with TemporaryDirectory(dir=target.parent) as temp_dir:
        staged = Path(temp_dir) / "integrated.db"
        initialize_db(staged)
        conn = connect_db(staged)
        try:
            conn.execute("BEGIN IMMEDIATE")

            for group in groups:
                record = fuse_group(group)
                tea_id = save_fused_record(
                    conn, record, "tea house", "Seoul", run_id, "csv_import"
                )

                for src in group:
                    if src["provider"] == "seoul_license":
                        save_license_evidence(conn, tea_id, src, len(group) == 2, timestamp)

            counts = {
                table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                for table in (
                    "tea_houses", "place_sources", "collection_logs",
                    "tea_house_details", "detail_evidence"
                )
            }
            expected = {
                "tea_houses": len(groups),
                "place_sources": expected_sources,
                "collection_logs": expected_sources,
                "tea_house_details": 0,
                "detail_evidence": expected_licenses,
            }
            if counts != expected:
                raise ValueError(f"Count mismatch: {counts} != {expected}")

            integrity = [r[0] for r in conn.execute("PRAGMA integrity_check")]
            fk_errors = conn.execute("PRAGMA foreign_key_check").fetchall()
            unknown = conn.execute(
                "SELECT COUNT(*) FROM tea_houses WHERE business_status = 'unknown'"
            ).fetchone()[0]
            if integrity != ["ok"] or fk_errors or unknown != len(groups):
                raise ValueError("Integrity, FK or business-status check failed")

            multi_source_count = conn.execute("""
                SELECT COUNT(*) FROM (
                    SELECT tea_house_id FROM place_sources
                    GROUP BY tea_house_id HAVING COUNT(*) = 2
                )
            """).fetchone()[0]
            expected_links = sum(len(g) == 2 for g in groups)
            if multi_source_count != expected_links:
                raise ValueError("Linked-group count mismatch")

            conn.commit()
        except BaseException:
            conn.rollback()
            raise
        finally:
            conn.close()

        if target.exists():
            raise FileExistsError(target)
        staged.rename(target)

    print("\n=== Integrated Database ===")
    for table, count in counts.items():
        print(f"{table}: {count}")
    print(f"Two-source candidate groups: {multi_source_count}")
    print(f"Canonical business status unknown: {unknown}")
    print("Integrity: ok")
    print("FK violations: []")
    print("Confirmed tea-house classification: not performed")
    print("API requests: 0")
    print(f"Database: {target}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sbiz-path", type=Path, default=DATA / "sbiz_tea_candidates_seoul.csv")
    parser.add_argument("--license-path", type=Path, default=DATA / "seoul_tea_licenses.csv")
    parser.add_argument("--decisions-path", type=Path, default=DATA / "license_link_decisions.csv")
    parser.add_argument("--db-path", type=Path, default=DEFAULT_DB)
    parser.add_argument("--approve-proposed-links", action="store_true")
    args = parser.parse_args()
    if not args.approve_proposed_links:
        parser.error("Review the proposed candidate links, then explicitly pass --approve-proposed-links.")

    timestamp = datetime.now(timezone.utc).isoformat()
    groups, sbiz_count, license_count, linked_count = build_groups(
        read_csv(args.sbiz_path), read_csv(args.license_path),
        read_csv(args.decisions_path), timestamp
    )
    print("=== Public Data Integration ===")
    print(f"SBIZ records: {sbiz_count}")
    print(f"License records: {license_count}")
    print(f"Approved provisional links: {linked_count}")
    print(f"Canonical candidate groups: {len(groups)}")
    build_database(args.db_path, groups, timestamp, sbiz_count + license_count, license_count)


if __name__ == "__main__":
    main()
