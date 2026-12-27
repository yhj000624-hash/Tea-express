"""Build a separate screened candidate DB using explicitly approved identity links.

The original integrated DB and input CSV files are never modified.
All links, including uncertain ones, remain provisional candidate identities.
"""
import argparse
import csv
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

DATA = Path("data_pipeline/data/processed")
DB_DIR = Path("data_pipeline/database")
SBIZ = "sbiz_public_data"
LICENSE = "seoul_license"
EXPECTED_EXCLUDED = {
    "3130000:3130000-104-2023-00165", "3180000:3180000-104-2014-00082",
    "3000000:3000000-104-2016-00199", "3000000:3000000-104-2016-00070",
    "3000000:3000000-104-2006-00008", "3000000:3000000-104-2012-00143",
    "3000000:3000000-104-2018-00097", "3000000:3000000-104-2026-00130",
    "3000000:3000000-104-2023-00105", "3010000:3010000-104-2015-00153",
    "3010000:3010000-104-2019-00166",
    "3150000:3150000-104-2014-00198", "3000000:3000000-104-2022-00168",
    "3000000:3000000-104-2011-00082", "3000000:3000000-104-2021-00135",
    "3000000:3000000-104-2019-00236", "3000000:3000000-104-2022-00137",
    "3000000:3000000-104-2026-00064", "3060000:3060000-104-2025-00118",
}

def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def count(conn, table):
    # Table names are fixed internal constants, not user input.
    return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]

def check_integrity(conn):
    if conn.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("Database integrity check failed.")
    if conn.execute("PRAGMA foreign_key_check").fetchall():
        raise ValueError("Foreign key violations detected.")
    mismatches = conn.execute("""
        SELECT COUNT(*) FROM detail_evidence AS e
        JOIN place_sources AS s USING (source_record_id)
        WHERE e.tea_house_id != s.tea_house_id
    """).fetchone()[0]
    if mismatches:
        raise ValueError("Evidence and source ownership mismatch.")

def source_index(conn):
    return {
        (provider, sid): (record_id, tea_id)
        for record_id, tea_id, provider, sid in conn.execute(
            "SELECT source_record_id, tea_house_id, provider, source_place_id FROM place_sources"
        )
    }

def approved_groups(rows):
    groups = {}
    used_members = set()
    for r in rows:
        anchor = (r["keep_provider"], r["keep_source_place_id"])
        member = (r["merge_provider"], r["merge_source_place_id"])
        if r["decision"] != "approved_provisional" or not r["note"].strip():
            raise ValueError("Every decision requires explicit approval and a note.")
        if r["confidence"] not in {"strong", "uncertain"}:
            raise ValueError("Invalid linkage confidence.")
        if anchor == member or member in used_members:
            raise ValueError("Repeated or self linkage.")
        used_members.add(member)
        groups.setdefault(anchor, []).append((member, r))
    if used_members.intersection(groups):
        raise ValueError("Overlapping merge groups.")
    if len(groups) != 8 or len(rows) != 9:
        raise ValueError("Expected 8 reviewed groups and 9 linkage edges.")
    return groups

def apply_review(conn, screened, decisions):
    check_integrity(conn)
    if [count(conn, t) for t in (
        "tea_houses", "place_sources", "collection_logs", "tea_house_details", "detail_evidence"
    )] != [239, 249, 249, 0, 143]:
        raise ValueError("Input DB differs from the reviewed 239-candidate snapshot.")
    index = source_index(conn)
    if Counter(k[0] for k in index) != {SBIZ: 106, LICENSE: 143}:
        raise ValueError("Unexpected provider distribution.")
    multiplicity = Counter(tid for _, tid in index.values())
    license_single = {
        sid for (provider, sid), (_, tid) in index.items()
        if provider == LICENSE and multiplicity[tid] == 1
    }
    keep_list = [r["source_place_id"].strip() for r in screened]
    keep = set(keep_list)
    if len(keep_list) != len(keep) or not keep <= license_single:
        raise ValueError("Screened CSV contains duplicate or unexpected IDs.")
    dropped = license_single - keep
    if len(keep) != 133 - len(EXPECTED_EXCLUDED) or dropped != EXPECTED_EXCLUDED:
        raise ValueError(
            f"Expected {133 - len(EXPECTED_EXCLUDED)} retained license-only IDs and {len(EXPECTED_EXCLUDED)} reviewed exclusions; "
            f"got {len(keep)} retained and {len(dropped)} excluded. "
            "Check the screened CSV (do not delete from the original DB)."
        )
    if any(r.get("screening_decision") == "exclude_candidate" for r in screened):
        raise ValueError("Screened CSV still contains an exclusion candidate.")

    groups = approved_groups(decisions)
    participants = set(groups) | {k for members in groups.values() for k, _ in members}
    if not participants <= index.keys():
        raise ValueError("An approved source ID is missing from the original DB.")
    participant_ids = [index[k][1] for k in participants]
    if len(set(participant_ids)) != len(participant_ids) or any(
        multiplicity[tid] != 1 for tid in participant_ids
    ):
        raise ValueError("A linkage is already grouped or overlaps an existing group.")
    if any(k[0] == LICENSE and k[1] in dropped for k in participants):
        raise ValueError("An excluded record was also approved for linkage.")

    # Original DB is retained; excluded rows are removed only from this copy.
    for sid in sorted(dropped):
        source_record_id, tid = index[(LICENSE, sid)]
        conn.execute("DELETE FROM detail_evidence WHERE tea_house_id = ?", (tid,))
        conn.execute("DELETE FROM collection_logs WHERE source_record_id = ?", (source_record_id,))
        conn.execute("DELETE FROM place_sources WHERE source_record_id = ?", (source_record_id,))
        conn.execute("DELETE FROM tea_houses WHERE tea_house_id = ?", (tid,))

    for anchor, members in groups.items():
        _, keep_tid = index[anchor]
        notes = [
            f"{r['confidence']}: {member[0]}:{member[1]} - {r['note']}"
            for member, r in members
        ]
        note = "Manual provisional identity linkage (not verified): " + "; ".join(notes)
        for member, _ in members:
            _, old_tid = index[member]
            conn.execute("UPDATE place_sources SET tea_house_id = ? WHERE tea_house_id = ?", (keep_tid, old_tid))
            conn.execute("UPDATE detail_evidence SET tea_house_id = ? WHERE tea_house_id = ?", (keep_tid, old_tid))
            conn.execute("DELETE FROM tea_houses WHERE tea_house_id = ?", (old_tid,))
        # Preserve the anchor's fields; fill only a missing phone when all
        # nonempty source phones are equivalent. No floor/status inference.
        phones = [p for (p,) in conn.execute(
            "SELECT source_phone FROM place_sources WHERE tea_house_id = ? AND source_phone IS NOT NULL",
            (keep_tid,)
        ) if p.strip()]
        normalized = {"".join(c for c in p if c.isdigit()) for p in phones}
        phone = phones[0] if len(normalized) == 1 and phones and next(iter(normalized)) else None
        conn.execute("""
            UPDATE tea_houses SET phone = COALESCE(NULLIF(TRIM(phone), ''), ?),
                updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
            WHERE tea_house_id = ?
        """, (phone, keep_tid))
        conn.execute("""
            UPDATE detail_evidence
            SET reference_note = COALESCE(reference_note || char(10), '') || ?
            WHERE tea_house_id = ?
        """, (note, keep_tid))

    result = {t: count(conn, t) for t in (
        "tea_houses", "place_sources", "collection_logs", "tea_house_details", "detail_evidence"
    )}
    expected = dict(tea_houses=239 - len(dropped) - len(decisions),
                    place_sources=249 - len(dropped), collection_logs=249 - len(dropped),
                    tea_house_details=0, detail_evidence=143 - len(dropped))
    if result != expected:
        raise ValueError(f"Unexpected result: {result}")
    check_integrity(conn)
    groups_two = conn.execute("""
        SELECT COUNT(*) FROM (
            SELECT tea_house_id FROM place_sources GROUP BY tea_house_id
            HAVING COUNT(DISTINCT provider) = 2
        )
    """).fetchone()[0]
    if groups_two != 17:
        raise ValueError("Unexpected cross-provider group count.")
    return result, groups_two

def build(source, dest, screened_path, decisions_path):
    if source.resolve() == dest.resolve() or dest.exists():
        raise FileExistsError("Destination must be new and different from source.")
    if not source.is_file():
        raise FileNotFoundError(source)
    screened, decisions = read_csv(screened_path), read_csv(decisions_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=dest.parent) as tmp:
        staged = Path(tmp) / "staged.db"
        with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as src:
            with closing(sqlite3.connect(staged)) as conn:
                src.backup(conn)
                conn.execute("PRAGMA foreign_keys = ON")
                with conn:
                    result, groups_two = apply_review(conn, screened, decisions)
        if dest.exists():
            raise FileExistsError(dest)
        staged.rename(dest)
    print(f"Screening exclusions: {len(EXPECTED_EXCLUDED)}")
    print("New reviewed groups: 8")
    print("Canonical records consolidated: 9")
    for name, n in result.items():
        print(f"{name}: {n}")
    print(f"Two-source candidate groups: {groups_two}")
    print("Integrity: ok")
    print("FK violations: []")
    print("Confirmed tea-house classification: not performed")
    print("API requests: 0")
    print(f"Database: {dest}")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-db", type=Path, default=DB_DIR / "tea_express_integrated_candidates.db")
    parser.add_argument("--db-path", type=Path, default=DB_DIR / "tea_express_screened_candidates.db")
    parser.add_argument("--screened-csv", type=Path, default=DATA / "seoul_license_screened.csv")
    parser.add_argument("--decisions-csv", type=Path, default=DATA / "candidate_merge_decisions.csv")
    parser.add_argument("--apply-reviewed-links", action="store_true", required=True)
    args = parser.parse_args()
    build(args.source_db, args.db_path, args.screened_csv, args.decisions_csv)

if __name__ == "__main__":
    main()
