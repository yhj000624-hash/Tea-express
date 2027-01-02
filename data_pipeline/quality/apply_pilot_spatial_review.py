"""Promote pilot spatial observations without promoting them to verified criteria."""
import argparse
import hashlib
import json
import sqlite3
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from stage_pilot_spatial_review import (
    DB, DATA, PILOTS, TABLES, build, check, counts, require, simulate,
)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def logical_digest(db):
    h = hashlib.sha256()
    for line in db.iterdump():
        h.update(line.encode("utf-8"))
        h.update(b"\n")
    return h.hexdigest()


def load_review(repo, db, review):
    facts = build(repo, db)
    require(json.loads(review.read_text(encoding="utf-8")) == facts,
            "Review no longer matches source reconstruction; stop")
    require(all(f["review_status"] == "pending_review" for f in facts),
            "Unexpected review status")
    print("Source reconstruction: PASS")
    print("Storage candidates:", len(facts), dict(Counter(f["attribute_name"] for f in facts)))
    return facts


def report(before, after):
    for t in TABLES:
        print(f"{t}: {before[t]} -> {after[t]} ({after[t]-before[t]:+d})")


def dry_run(src, facts):
    with closing(sqlite3.connect(":memory:")) as mem:
        src.backup(mem)
        mem.execute("PRAGMA foreign_keys=ON")
        check(mem)
        before = counts(mem)
        mem.execute("BEGIN")
        first = simulate(mem, facts)
        after = counts(mem)
        second = simulate(mem, facts)
        require(not any(k.startswith("inserted") for k in second), "Second pass inserted records")
        require(counts(mem) == after, "Second pass changed counts")
        check(mem)
        mem.rollback()
        require(counts(mem) == before, "Rollback count mismatch")
        check(mem)
        print("=== IN-MEMORY DRY RUN ===")
        report(before, after)
        print("First pass:", first)
        print("Second pass / rollback / integrity / foreign keys: PASS")
        return before, after, first


def audit(db, facts):
    check(db)
    by_attr = Counter()
    coverage = {}
    states = Counter()
    freshness = Counter()
    route_review = Counter()
    nearby_by_type = {}
    route_by_type = {}
    for f in facts:
        tid, name, scope = f["tea_house_id"], f["attribute_name"], f["scope_key"]
        row = db.execute(
            """SELECT a.attribute_value_json,s.collection_status,s.verification_status,
                      s.freshness_status,s.field_state_id
               FROM tea_house_attributes a JOIN recommendation_field_states s
                 ON s.tea_house_id=a.tea_house_id AND s.attribute_id=a.attribute_id
                AND s.field_name=a.attribute_name
               WHERE a.tea_house_id=? AND a.attribute_name=? AND a.scope_key=?""",
            (tid, name, scope)).fetchone()
        require(row is not None, f"Missing attribute/state {(tid,name,scope)}")
        require(json.loads(row[0]) == f["value"], f"Different attribute {(tid,name,scope)}")
        require(row[1] == "collected", f"Not marked collected {(tid,name,scope)}")
        ev = db.execute(
            """SELECT observed_value_json,source_type,source_url,reference_note,collected_at
               FROM recommendation_evidence WHERE field_state_id=?""", (row[4],)).fetchall()
        identity = (f["source_type"], f["source_url"], f["reference_note"], f["collected_at"])
        require(any(json.loads(e[0]) == f["value"] and tuple(e)[1:] == identity for e in ev),
                f"Missing source evidence {(tid,name,scope)}")
        by_attr[name] += 1
        coverage.setdefault(name, set()).add(tid)
        states[row[2]] += 1
        freshness[row[3]] += 1
        if name == "nearby_destination":
            kind = f["value"]["type"]
            nearby_by_type.setdefault(kind, set()).add(tid)
    dest_types = {(f["tea_house_id"], f["scope_key"]): f["value"]["type"]
                  for f in facts if f["attribute_name"] == "nearby_destination"}
    for f in facts:
        if f["attribute_name"] == "walking_connection":
            tid = f["tea_house_id"]
            kind = dest_types[(tid, f["scope_key"])]
            route_by_type.setdefault(kind, set()).add(tid)
            route_review.update(f["value"]["quality_flags"])
    print("=== POST-APPLY READ-ONLY AUDIT ===")
    print("Source evidence linked:", sum(by_attr.values()), "/", len(facts))
    print("Verification status:", dict(states))
    print("Freshness status:", dict(freshness))
    for name in sorted(by_attr):
        print(f"{name}: {by_attr[name]} observations, {len(coverage[name])}/{len(PILOTS)} pilot stores")
    print("Nearby candidate coverage:", {k: len(v) for k,v in nearby_by_type.items()})
    print("Route estimate coverage:", {k: len(v) for k,v in route_by_type.items()})
    missing = sorted(PILOTS - coverage.get("nearby_destination", set()))
    print("No selected nearby observation (not evidence of absence):", missing)
    print("Route diagnostic flags (can overlap):", dict(route_review))
    print("Integrity / foreign keys / evidence links: PASS")
    print("No Agent criterion status assigned.")


def apply(path, repo, review, expected_before, expected_after, expected_first):
    with closing(sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, timeout=15)) as db:
        db.execute("PRAGMA foreign_keys=ON")
        check(db)
        facts = load_review(repo, db, review)
        require(counts(db) == expected_before, "DB counts changed after dry run")
        if not any(k.startswith("inserted") for k in expected_first):
            print("Already stored; no writes or backup needed.")
            audit(db, facts)
            return
        version = db.execute("PRAGMA data_version").fetchone()[0]
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        backup = path.with_name(path.stem + "_before_pilot_spatial_" + stamp + ".db")
        # Exclusive file creation prevents accidental overwrite.
        with backup.open("xb"):
            pass
        with closing(sqlite3.connect(backup)) as saved:
            db.backup(saved)
            check(saved)
            backup_logical = logical_digest(saved)
        print("Backup created and integrity checked:", backup)
        try:
            db.execute("BEGIN IMMEDIATE")
            require(db.execute("PRAGMA data_version").fetchone()[0] == version,
                    "Concurrent database change; abort")
            require(logical_digest(db) == backup_logical, "Backup does not match live DB")
            require(counts(db) == expected_before, "DB counts changed before apply")
            result = simulate(db, facts)
            require(result == expected_first, "Apply differs from dry run")
            require(counts(db) == expected_after, "Unexpected post-insert counts")
            check(db)
            db.commit()
        except BaseException:
            db.rollback()
            raise
        print("=== APPLY ===")
        report(expected_before, counts(db))
        print("Backup logical comparison / commit: PASS")
        audit(db, facts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--review", type=Path, default=Path(DATA) / "pilot_spatial_review.json")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true", help="Explicitly authorize storage as unverified observations")
    mode.add_argument("--audit", action="store_true", help="Read-only audit of applied observations")
    args = parser.parse_args()
    repo = args.repo.resolve()
    path = repo / DB
    review = repo / args.review
    original = sha(path)
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as src:
        facts = load_review(repo, src, review)
        if args.audit:
            audit(src, facts)
        else:
            before, after, first = dry_run(src, facts)
    require(sha(path) == original, "Original DB changed during read-only phase")
    print("Original DB SHA-256 unchanged during read-only phase: PASS")
    if args.apply:
        print("Storage authorized only; verification, freshness and recommendation remain unapproved.")
        apply(path, repo, review, before, after, first)
    else:
        print("No persistent changes.")
    print("No API calls.")


if __name__ == "__main__":
    main()
