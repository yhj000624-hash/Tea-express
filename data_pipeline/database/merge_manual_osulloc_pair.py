"""One explicitly reviewed venue-level merge: tea_house_id 51 -> 55.

Default dry run is read-only. --apply creates a SQLite backup and moves the
single expected source record and six pending enrichment candidates, then
removes only the redundant canonical row. Exact redundant candidates are
archived only when no associated references exist.
All original source records/industry labels and collection logs are preserved.
If unexpected dependencies or differing canonical facts exist, stop without
merging. This is a human-approved project-level venue grouping, not a legal
business-entity identity determination or independently verified ground truth.
"""
from __future__ import annotations

import argparse
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "database/tea_express_recommendation_v1.db"
OUT = ROOT / "data/processed"

DONOR, SURVIVOR = 51, 55
DECISION = {
    "decision_id": "manual-entity-resolution-51-55-v1",
    "remove_canonical_id": DONOR,
    "retain_canonical_id": SURVIVOR,
    "decision_scope": "recommendation_venue_identity",
    "decision_type": "human_approved_pair_specific_category_exception",
    "migration_revision": 2,
    "candidate_migration_policy": "Move pending unverified/unclear candidates without promotion; archive exact redundant pending observations only if unreferenced.",
    "exception_code": "SOURCE_CATEGORY_REVIEW:sbiz_public_data",
    "provider": "sbiz_public_data",
    "donor_source_id": "MA010120220807086726",
    "survivor_source_id": "MA0106202201A1117271",
    "donor_source_category": "반찬/식료품 소매업",
    "survivor_source_category": "백반/한정식",
    "reason_ko": "두 대표 레코드의 도로명 주소, 지번 주소와 좌표가 동일하고 상호가 같은 오설록 브랜드에 해당한다. 상품 판매와 찻집 운영이 별도 업종으로 등록됐을 가능성을 고려하여 사용자 승인 하에 추천 장소 단위에서 예외 병합한다. 원본 사업체 식별자와 업종은 보존한다.",
    "reason_en": "The two canonical records share the same road address, land-lot address and coordinates and refer to the Osulloc brand. With user approval, the category difference is accepted as a pair-specific exception for recommendation venue grouping, because retail and food-service activities may be registered separately. Original establishment identifiers and categories are retained.",
    "identity_limitation": "Same physical recommendation venue is a human-approved assumption; separate legal entities or separate counters have not been independently ruled out.",
}


def now():
    return datetime.now(timezone.utc).isoformat()


def js(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2)


def ident(name):
    return '"' + name.replace('"', '""') + '"'


def exists(conn, name):
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone() is not None


def check_db(conn):
    if [tuple(r) for r in conn.execute("PRAGMA integrity_check")] != [("ok",)]:
        raise RuntimeError("Integrity check failed")
    if conn.execute("PRAGMA foreign_key_check").fetchone():
        raise RuntimeError("Foreign key violations found")


def source_rows(conn, sid):
    return [dict(r) for r in conn.execute(
        "SELECT * FROM place_sources WHERE tea_house_id=? ORDER BY source_record_id", (sid,))]


def dependencies(conn):
    """Check all direct FK dependencies and possible tea_house_id columns."""
    blocked = {}
    for (table,) in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"):
        if table in ("tea_houses", "place_sources"):
            continue
        columns = {r[1] for r in conn.execute(f"PRAGMA table_info({ident(table)})")}
        references = {r[3] for r in conn.execute(f"PRAGMA foreign_key_list({ident(table)})") if r[2] == "tea_houses"}
        if "tea_house_id" in columns:
            references.add("tea_house_id")
        for column in references:
            n = conn.execute(f"SELECT COUNT(*) FROM {ident(table)} WHERE {ident(column)}=?", (DONOR,)).fetchone()[0]
            if n:
                blocked[f"{table}.{column}"] = n
    return blocked


def candidate_plan(conn):
    """Review all six pending observations; never promote them to verified facts."""
    columns = {r[1] for r in conn.execute("PRAGMA table_info(enrichment_candidates)")}
    required = {"candidate_id","tea_house_id","field_name","observed_value",
                "source_url","collected_at","verification_status","usage_status"}
    if not required.issubset(columns):
        return [], ["Unexpected enrichment_candidates schema"]
    rows = [dict(r) for r in conn.execute(
        "SELECT * FROM enrichment_candidates WHERE tea_house_id=? ORDER BY candidate_id", (DONOR,))]
    actions, blockers = [], []
    if len(rows) != 6:
        blockers.append(f"Expected 6 donor enrichment candidates; found {len(rows)}")
    for row in rows:
        cid = row["candidate_id"]
        if row["verification_status"] != "unverified" or row["usage_status"] != "unclear":
            blockers.append(f"Candidate {cid} is not unverified/unclear; dedicated review required")
        # A linked observation cannot simply be moved or removed. Check direct
        # FKs plus known legacy candidate reference columns.
        for (table,) in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"):
            if table == "enrichment_candidates":
                continue
            table_cols = {r[1] for r in conn.execute(f"PRAGMA table_info({ident(table)})")}
            refs = {r[3] for r in conn.execute(f"PRAGMA foreign_key_list({ident(table)})")
                    if r[2] == "enrichment_candidates"}
            refs |= table_cols & {"legacy_candidate_id", "enrichment_candidate_id"}
            for column in refs:
                if conn.execute(f"SELECT 1 FROM {ident(table)} WHERE {ident(column)}=? LIMIT 1", (cid,)).fetchone():
                    blockers.append(f"Candidate {cid} referenced by {table}.{column}")
        matches = [dict(r) for r in conn.execute("""SELECT * FROM enrichment_candidates
            WHERE tea_house_id=? AND field_name=? AND observed_value IS ? AND source_url=?""",
            (SURVIVOR,row["field_name"],row["observed_value"],row["source_url"]))]
        if len(matches) > 1:
            blockers.append(f"Candidate {cid} has ambiguous duplicate targets")
        if matches and any(m["verification_status"] != "unverified" or m["usage_status"] != "unclear" for m in matches):
            blockers.append(f"Candidate {cid} duplicates a reviewed target candidate")
        actions.append({"original_candidate": row,
                        "action": "archive_exact_duplicate" if len(matches)==1 else "move_pending",
                        "existing_survivor_candidate": matches[0] if len(matches)==1 else None})
    return actions, blockers


def plan(conn):
    check_db(conn)
    a = conn.execute("SELECT * FROM tea_houses WHERE tea_house_id=?", (DONOR,)).fetchone()
    b = conn.execute("SELECT * FROM tea_houses WHERE tea_house_id=?", (SURVIVOR,)).fetchone()
    if a is None:
        if exists(conn, "entity_resolution_merge_log") and conn.execute(
            "SELECT 1 FROM entity_resolution_merge_log WHERE removed_tea_house_id=? AND retained_tea_house_id=?", (DONOR, SURVIVOR)).fetchone() and b is not None:
            return {"status": "already_applied", "decision": DECISION}
        raise RuntimeError("Donor 51 does not exist and no matching merge log was found")
    if b is None:
        raise RuntimeError("Survivor 55 does not exist")
    a, b = dict(a), dict(b)
    blockers = []
    if a.get("name_ko") != "오설록" or b.get("name_ko") != "오설록용산파크점":
        blockers.append("Canonical names differ from the approved pair")
    for field in ("road_address", "jibun_address", "latitude", "longitude"):
        if a.get(field) is None or a.get(field) != b.get(field):
            blockers.append(f"Approved match condition changed: {field}")
    if a.get("road_address") != "서울특별시 용산구 한강대로 100":
        blockers.append("Unexpected road address")
    # Refuse to discard differing non-empty canonical facts. Donor name is
    # intentionally archived and preserved as source_name; timestamps are archived.
    ignored = {"tea_house_id", "name_ko", "created_at", "updated_at"}
    for field, value in a.items():
        if field in ignored or value is None or value == "" or value == "unknown":
            continue
        if b.get(field) != value:
            blockers.append(f"Unresolved donor canonical value: {field}")

    donor_sources = source_rows(conn, DONOR)
    target_sources = source_rows(conn, SURVIVOR)
    expected_a = [s for s in donor_sources if s["provider"] == DECISION["provider"] and
                  s["source_place_id"] == DECISION["donor_source_id"] and
                  s["source_category"] == DECISION["donor_source_category"] and
                  s["source_name"] == a["name_ko"] and s["source_address"] == a["road_address"]]
    expected_b = [s for s in target_sources if s["provider"] == DECISION["provider"] and
                  s["source_place_id"] == DECISION["survivor_source_id"] and
                  s["source_category"] == DECISION["survivor_source_category"] and
                  s["source_name"] == b["name_ko"] and s["source_address"] == b["road_address"]]
    if len(donor_sources) != 1 or len(expected_a) != 1 or len(expected_b) != 1:
        blockers.append("Original source records/categories no longer match the approved case")
    deps = dependencies(conn)
    migrations, migration_blockers = candidate_plan(conn)
    blockers.extend(migration_blockers)
    # This one dependency is now explicitly handled by the migration plan.
    deps.pop("enrichment_candidates.tea_house_id", None)
    if deps:
        blockers.append("Donor has linked data requiring dedicated migration")
    return {"status": "blocked" if blockers else "ready",
            "decision": DECISION, "blockers": blockers, "blocking_dependencies": deps,
            "original_donor": a, "original_survivor": b,
            "candidate_migrations": migrations,
            "candidate_count_before": conn.execute("SELECT COUNT(*) FROM enrichment_candidates").fetchone()[0],
            "donor_sources": donor_sources, "survivor_sources_before": target_sources,
            "canonical_count_before": conn.execute("SELECT COUNT(*) FROM tea_houses").fetchone()[0],
            "place_sources_count_before": conn.execute("SELECT COUNT(*) FROM place_sources").fetchone()[0],
            "collection_logs_count_before": conn.execute("SELECT COUNT(*) FROM collection_logs").fetchone()[0]}


def apply(conn, report):
    if report["status"] != "ready":
        raise RuntimeError("Merge preconditions failed")
    conn.execute("""CREATE TABLE IF NOT EXISTS entity_resolution_merge_log (
        merge_id INTEGER PRIMARY KEY,
        removed_tea_house_id INTEGER NOT NULL UNIQUE,
        retained_tea_house_id INTEGER NOT NULL,
        decision_id TEXT NOT NULL UNIQUE,
        decision_json TEXT NOT NULL CHECK(json_valid(decision_json)),
        original_donor_json TEXT NOT NULL CHECK(json_valid(original_donor_json)),
        original_survivor_json TEXT NOT NULL CHECK(json_valid(original_survivor_json)),
        original_donor_sources_json TEXT NOT NULL CHECK(json_valid(original_donor_sources_json)),
        candidate_migrations_json TEXT NOT NULL DEFAULT '[]' CHECK(json_valid(candidate_migrations_json)),
        applied_at TEXT NOT NULL,
        CHECK(removed_tea_house_id != retained_tea_house_id),
        FOREIGN KEY(retained_tea_house_id) REFERENCES tea_houses(tea_house_id) ON DELETE RESTRICT
    ) STRICT""")
    if "candidate_migrations_json" not in {r[1] for r in conn.execute("PRAGMA table_info(entity_resolution_merge_log)")}:
        conn.execute("""ALTER TABLE entity_resolution_merge_log ADD COLUMN
            candidate_migrations_json TEXT NOT NULL DEFAULT '[]' CHECK(json_valid(candidate_migrations_json))""")
    conn.execute("""INSERT INTO entity_resolution_merge_log
        (removed_tea_house_id,retained_tea_house_id,decision_id,decision_json,
         original_donor_json,original_survivor_json,original_donor_sources_json,candidate_migrations_json,applied_at)
        VALUES (?,?,?,?,?,?,?,?,?)""",
        (DONOR,SURVIVOR,DECISION["decision_id"],js(DECISION),
         js(report["original_donor"]),js(report["original_survivor"]),js(report["donor_sources"]),js(report["candidate_migrations"]),now()))
    changed = conn.execute("""UPDATE place_sources SET tea_house_id=?
        WHERE tea_house_id=? AND provider=? AND source_place_id=? AND source_category=?""",
        (SURVIVOR,DONOR,DECISION["provider"],DECISION["donor_source_id"],DECISION["donor_source_category"])).rowcount
    if changed != 1 or conn.execute("SELECT 1 FROM place_sources WHERE tea_house_id=?", (DONOR,)).fetchone():
        raise RuntimeError("Source move count/preconditions failed")
    moved, archived = 0, 0
    for migration in report["candidate_migrations"]:
        cid = migration["original_candidate"]["candidate_id"]
        if migration["action"] == "archive_exact_duplicate":
            # The entire donor row is preserved in the merge log and report.
            # The identical surviving observation remains in enrichment_candidates.
            n = conn.execute("""DELETE FROM enrichment_candidates
                WHERE candidate_id=? AND tea_house_id=?
                  AND verification_status='unverified' AND usage_status='unclear'""",
                (cid,DONOR)).rowcount
            archived += 1
        else:
            n = conn.execute("""UPDATE enrichment_candidates SET tea_house_id=?
                WHERE candidate_id=? AND tea_house_id=?
                  AND verification_status='unverified' AND usage_status='unclear'""",
                (SURVIVOR,cid,DONOR)).rowcount
            moved += 1
        if n != 1:
            raise RuntimeError(f"Candidate migration failed for {cid}")
    if conn.execute("SELECT 1 FROM enrichment_candidates WHERE tea_house_id=?", (DONOR,)).fetchone():
        raise RuntimeError("Unmigrated enrichment candidates remain")
    if conn.execute("DELETE FROM tea_houses WHERE tea_house_id=?", (DONOR,)).rowcount != 1:
        raise RuntimeError("Canonical removal count failed")
    conn.execute("UPDATE tea_houses SET updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE tea_house_id=?", (SURVIVOR,))
    after = {table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
             for table in ("tea_houses", "place_sources", "collection_logs", "enrichment_candidates")}
    if after["tea_houses"] != report["canonical_count_before"]-1 or after["place_sources"] != report["place_sources_count_before"] or after["collection_logs"] != report["collection_logs_count_before"]:
        raise RuntimeError("Post-merge counts differ from expected")
    if moved + archived != 6 or after["enrichment_candidates"] != report["candidate_count_before"]-archived:
        raise RuntimeError("Post-merge enrichment candidate count differs from expected")
    check_db(conn)
    report.update(status="applied", counts_after=after, candidates_moved=moved, candidates_archived=archived,
                  survivor_sources_after=source_rows(conn, SURVIVOR))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--db", type=Path, default=DB)
    parser.add_argument("--output-dir", type=Path, default=OUT)
    args = parser.parse_args()
    if not args.db.is_file():
        raise FileNotFoundError(args.db)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    output = args.output_dir / f"manual_entity_resolution_51_55_{stamp}.json"
    mode = "rw" if args.apply else "ro"
    uri = args.db.resolve().as_uri()
    with closing(sqlite3.connect(uri+"?mode="+mode, uri=True)) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        report = plan(conn)
        if args.apply and report["status"] == "ready":
            # SQLite backup includes current committed WAL contents, if any.
            # Hold a write reservation while backing up using a separate reader.
            conn.execute("BEGIN IMMEDIATE")
            try:
                report = plan(conn)
                if report["status"] != "ready":
                    raise RuntimeError("Preconditions changed before merge")
                backup = args.db.with_name(f"{args.db.stem}_before_merge_51_55_{stamp}.db")
                with backup.open("xb"):
                    pass
                with closing(sqlite3.connect(uri+"?mode=ro", uri=True)) as reader, closing(sqlite3.connect(backup)) as target:
                    reader.backup(target)
                    check_db(target)
                report["backup_path"] = str(backup)
                apply(conn, report)
                # Prepare a report, but do not publish an applied status until
                # SQLite commits. The durable decision log is in SQLite itself.
                temp = output.with_suffix(".pending")
                with temp.open("x", encoding="utf-8") as f:
                    f.write(js(report))
                conn.commit()
            except BaseException:
                conn.rollback()
                raise
            try:
                temp.replace(output)
            except OSError:
                print("Merge committed; external decision report rename failed.")
                print("The SQLite entity_resolution_merge_log is authoritative.")
                raise
        else:
            with output.open("x", encoding="utf-8") as f:
                f.write(js(report))
    print("=== Manual entity-resolution exception: 51 -> 55 ===")
    print("Status:", report["status"])
    print("Approved exception: SOURCE_CATEGORY_REVIEW:sbiz_public_data (this pair only)")
    if report["status"] == "ready":
        print("Canonical venues before:", report["canonical_count_before"])
        print("Expected canonical venues after:", report["canonical_count_before"]-1)
        print("Source records to move:", len(report["donor_sources"]))
        migrations = report["candidate_migrations"]
        print("Pending enrichment candidates to move:", sum(m["action"]=="move_pending" for m in migrations))
        print("Exact duplicate pending candidates to archive:", sum(m["action"]=="archive_exact_duplicate" for m in migrations))
        for m in migrations:
            r=m["original_candidate"]
            print(f' - {r["candidate_id"]} {r["field_name"]}: {m["action"]} (unverified/unclear)')
        print("Blocking dependencies: 0")
        print("DRY RUN: database unchanged")
    elif report["status"] == "blocked":
        print("BLOCKED: no database modifications")
        for reason in report["blockers"]:
            print(" -",reason)
        for k,v in report["blocking_dependencies"].items():
            print(f" - {k}: {v}")
    elif report["status"] == "applied":
        print("Canonical venues after:", report["counts_after"]["tea_houses"])
        print("Source records after:", report["counts_after"]["place_sources"])
        print("Collection logs after:", report["counts_after"]["collection_logs"])
        print("Pending candidates moved:", report["candidates_moved"])
        print("Exact duplicate candidates archived:", report["candidates_archived"])
        print("Enrichment candidates after:", report["counts_after"]["enrichment_candidates"])
        print("Backup:", report["backup_path"])
        print("Integrity: ok; foreign key violations: 0")
        print("APPLIED: 51 removed as canonical row; original source records preserved")
    else:
        print("Already applied; no database modifications")
    print("Decision record:", output)


if __name__ == "__main__":
    main()
