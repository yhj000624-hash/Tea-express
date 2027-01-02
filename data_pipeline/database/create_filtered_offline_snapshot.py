"""Create a filtered derivative of offline_ready; never modify the original.

Default: dry-run against a temporary in-memory SQLite copy.
--apply: create tea_express_offline_ready_filtered.db, refusing overwrite.
Only the explicitly approved 51 -> 55 merge and scope exclusions 198/245 apply.
"""
import argparse
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "data_pipeline/database/tea_express_offline_ready.db"
OUTPUT = ROOT / "data_pipeline/database/tea_express_offline_ready_filtered.db"
DONOR, KEEP = 51, 55
EXCLUDED = {198: "공차상암DMC점", 245: "헤이티 홍대점"}
EXPECTED = {DONOR: "오설록", KEEP: "오설록용산파크점", **EXCLUDED}
TABLES = {"tea_houses", "place_sources", "collection_logs", "detail_evidence",
          "tea_house_details", "enrichment_candidates"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def integrity(conn):
    require(conn.execute("PRAGMA integrity_check").fetchall() == [("ok",)],
            "Integrity check failed.")
    require(not conn.execute("PRAGMA foreign_key_check").fetchall(),
            "Foreign key violations.")


def count(conn, table, where="", params=()):
    require(table in TABLES, "Unknown table.")
    return conn.execute(f"SELECT COUNT(*) FROM {table} " + where, params).fetchone()[0]


def verify(conn):
    tables = {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
    require(tables == TABLES, "Unexpected schema. This script is only for the original offline_ready snapshot.")
    require(not conn.execute("SELECT name FROM sqlite_master WHERE type='trigger'").fetchall(),
            "Unexpected triggers; manual review required.")
    integrity(conn)
    require(count(conn, "tea_houses") == 219, "Expected the original 219-venue snapshot.")
    records = {}
    for sid, name in EXPECTED.items():
        row = conn.execute("SELECT name_ko,road_address,latitude,longitude FROM tea_houses WHERE tea_house_id=?",
                           (sid,)).fetchone()
        require(row is not None and row[0] == name, f"Unexpected venue identity for ID {sid}.")
        records[sid] = row
    a, b = records[DONOR], records[KEEP]
    require(a[1] == b[1] == "서울특별시 용산구 한강대로 100"
            and None not in a[2:] and a[2:] == b[2:],
            "Approved Osulloc pair address/coordinates do not match.")
    expected_sources = {
        DONOR: ("MA010120220807086726", "반찬/식료품 소매업"),
        KEEP: ("MA0106202201A1117271", "백반/한정식"),
    }
    for sid, (source_id, category) in expected_sources.items():
        require(conn.execute(
            "SELECT 1 FROM place_sources WHERE tea_house_id=? AND provider='sbiz_public_data'"
            " AND source_place_id=? AND source_category=?",
            (sid, source_id, category)).fetchone() is not None,
            f"Original source identity changed for {sid}.")
    require(count(conn, "tea_house_details", "WHERE tea_house_id=?", (DONOR,)) == 0,
            "Donor contains detailed attributes needing manual migration.")
    require(count(conn, "detail_evidence", "WHERE tea_house_id=?", (DONOR,)) == 0,
            "Donor contains integrated evidence needing manual migration.")
    require(not conn.execute("""
        SELECT 1 FROM detail_evidence e JOIN place_sources p USING(source_record_id)
        WHERE e.tea_house_id != p.tea_house_id
          AND (e.tea_house_id IN (51,55,198,245) OR p.tea_house_id IN (51,55,198,245))
        LIMIT 1
    """).fetchone(), "Evidence linked to a different venue; manual review required.")
    # Do not silently drop distinct canonical information from the duplicate.
    cols = ("name_en", "road_address", "jibun_address", "latitude", "longitude",
            "phone", "category", "business_status", "district", "website_url")
    vals = [conn.execute("SELECT " + ",".join(cols) +
                         " FROM tea_houses WHERE tea_house_id=?", (sid,)).fetchone()
            for sid in (DONOR, KEEP)]
    for col, donor, keeper in zip(cols, *vals):
        require(donor in (None, "", "unknown") or donor == keeper,
                f"Donor has unique/conflicting canonical {col}; manual review required.")
    return records


def cleanup(conn, records):
    before = {t: count(conn, t) for t in sorted(TABLES)}
    moved = conn.execute("UPDATE place_sources SET tea_house_id=? WHERE tea_house_id=?",
                         (KEEP, DONOR)).rowcount
    pending_moved = pending_redundant = 0
    for candidate in conn.execute("""
        SELECT candidate_id,field_name,observed_value,source_url,verification_status,usage_status
        FROM enrichment_candidates WHERE tea_house_id=? ORDER BY candidate_id
    """, (DONOR,)).fetchall():
        cid, field, value, url, vstatus, ustatus = candidate
        duplicate = conn.execute("""
            SELECT candidate_id,verification_status,usage_status
            FROM enrichment_candidates WHERE tea_house_id=? AND field_name=?
              AND observed_value IS ? AND source_url=? LIMIT 1
        """, (KEEP, field, value, url)).fetchone()
        require((vstatus, ustatus) == ("unverified", "unclear"),
                "Donor candidate has review decisions; manual review required.")
        if duplicate:
            require(duplicate[1:] == (vstatus, ustatus), "Candidate review status conflict.")
            conn.execute("DELETE FROM enrichment_candidates WHERE candidate_id=?", (cid,))
            pending_redundant += 1
        else:
            conn.execute("UPDATE enrichment_candidates SET tea_house_id=? WHERE candidate_id=?",
                         (KEEP, cid))
            pending_moved += 1
    conn.execute("DELETE FROM tea_houses WHERE tea_house_id=?", (DONOR,))
    require(count(conn, "place_sources") == before["place_sources"],
            "Duplicate merge lost source records.")
    require(count(conn, "collection_logs") == before["collection_logs"],
            "Duplicate merge lost collection history.")
    removals = {}
    for sid in EXCLUDED:
        removed = {}
        # The original snapshot retains these rows and their associated data.
        for table in ("detail_evidence", "enrichment_candidates", "tea_house_details"):
            removed[table] = conn.execute(f"DELETE FROM {table} WHERE tea_house_id=?", (sid,)).rowcount
        removed["collection_logs"] = conn.execute("""
            DELETE FROM collection_logs WHERE source_record_id IN
                (SELECT source_record_id FROM place_sources WHERE tea_house_id=?)
        """, (sid,)).rowcount
        for table in ("place_sources", "tea_houses"):
            removed[table] = conn.execute(f"DELETE FROM {table} WHERE tea_house_id=?", (sid,)).rowcount
        removals[sid] = removed
    after = {t: count(conn, t) for t in sorted(TABLES)}
    require(after["tea_houses"] == 216, "Unexpected filtered venue count.")
    require(after["place_sources"] == before["place_sources"] - sum(
        r["place_sources"] for r in removals.values()), "Unexpected source count.")
    require(after["collection_logs"] == before["collection_logs"] - sum(
        r["collection_logs"] for r in removals.values()), "Unexpected log count.")
    require(after["enrichment_candidates"] == before["enrichment_candidates"] -
            pending_redundant - sum(r["enrichment_candidates"] for r in removals.values()),
            "Unexpected pending candidate count.")
    conn.execute("""
        CREATE TABLE offline_scope_cleanup_log (
            tea_house_id INTEGER PRIMARY KEY, name_ko TEXT NOT NULL,
            decision TEXT NOT NULL, retained_tea_house_id INTEGER,
            reason TEXT NOT NULL, recorded_at TEXT NOT NULL, details_json TEXT NOT NULL
        )
    """)
    ts = datetime.now(timezone.utc).isoformat()
    conn.execute("INSERT INTO offline_scope_cleanup_log VALUES(?,?,?,?,?,?,?)",
                 (DONOR, records[DONOR][0], "merged", KEEP,
                  "Manual same-store approval; source-category exception only for this pair",
                  ts, json.dumps({"source_records_moved": moved, "pending_moved": pending_moved,
                                  "redundant_pending_removed": pending_redundant})))
    for sid, name in EXCLUDED.items():
        conn.execute("INSERT INTO offline_scope_cleanup_log VALUES(?,?,?,?,?,?,?)",
                     (sid, name, "out_of_scope", None, "User excluded bubble-tea chain",
                      ts, json.dumps(removals[sid])))
    integrity(conn)
    print("=== Approved offline-ready cleanup ===")
    print("Merged:", DONOR, records[DONOR][0], "->", KEEP, records[KEEP][0])
    print("Preserved duplicate source records:", moved)
    print("Pending candidates moved:", pending_moved, "| redundant:", pending_redundant)
    for sid, changes in removals.items():
        print("Excluded:", sid, EXCLUDED[sid], "| removed in derivative:", changes)
    print("Before:", before)
    print("After: ", after)
    print("Integrity: ok | Foreign key violations: 0")
    print("Other duplicate candidates: unchanged | Dasarang: unchanged")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=SOURCE)
    parser.add_argument("--out", type=Path, default=OUTPUT)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    created = False
    try:
        require(args.db.is_file(), f"Input DB not found: {args.db}")
        require(args.db.resolve() != args.out.resolve(), "Output must differ from original.")
        with closing(sqlite3.connect(args.db.resolve().as_uri() + "?mode=ro", uri=True)) as src:
            src.execute("PRAGMA query_only=ON")
            if args.apply:
                args.out.parent.mkdir(parents=True, exist_ok=True)
                with args.out.open("xb"):
                    created = True
            with closing(sqlite3.connect(args.out if args.apply else ":memory:")) as dst:
                src.backup(dst)
                dst.execute("PRAGMA foreign_keys=ON")
                records = verify(dst)
                with dst:
                    dst.execute("BEGIN")
                    cleanup(dst, records)
        print("Original database modifications: None")
        print("API requests: 0")
        print("APPLIED: " + str(args.out) if args.apply else "DRY RUN: no files changed")
    except (Exception, KeyboardInterrupt) as exc:
        if created:
            args.out.unlink(missing_ok=True)
        parser.exit(1, f"STOPPED: {exc}\n")


if __name__ == "__main__":
    main()
