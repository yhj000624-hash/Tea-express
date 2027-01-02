"""Register user-approved brand scope exclusions; retain all source records.

Dry run is read-only. --apply creates an exclusion registry and a scope-filtered
view. It does not confirm eligibility, current opening, or tea relevance.
No deletions, category changes, or API calls.
"""
from __future__ import annotations

import argparse
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import json
import sqlite3
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "database/tea_express_recommendation_v1.db"
OUT = ROOT / "data/processed"
PILOT_IDS = (240,90,247,115,241,244,74,79,242,122,246,83,91,119,186,245,68,243,62,50,151,55,61,18,63)
BRANDS = {
    "gong_cha": ("공차", "gongcha"),
    "heytea": ("헤이티", "heytea"),
}
RULE_VERSION = "recommendation-scope-v1"
REASON_CODE = "OUT_OF_RECOMMENDATION_SCOPE"
REASON = "User-approved exclusion of bubble-tea-focused Gong cha and HEYTEA from the Tea-Express recommendation domain."
REASON_KO = "버블티 중심 음료점인 공차와 헤이티를 사용자가 정의한 Tea-Express 추천 범위에서 제외한다."


def normalise(value):
    return "".join(ch for ch in unicodedata.normalize("NFKC", str(value or "")).casefold() if ch.isalnum())


def brand_for(value):
    normalized = normalise(value)
    matches = [brand for brand, aliases in BRANDS.items()
               if any(normalized.startswith(normalise(alias)) for alias in aliases)]
    return matches[0] if len(matches) == 1 else None


def exists(conn, name):
    return conn.execute("SELECT 1 FROM sqlite_master WHERE name=?", (name,)).fetchone() is not None


def plan(conn):
    excluded_by_id = {}
    if exists(conn, "recommendation_scope_exclusions"):
        excluded_by_id = {r["tea_house_id"]: dict(r) for r in conn.execute(
            "SELECT * FROM recommendation_scope_exclusions")}
    proposed, held = [], []
    sources = {}
    for r in conn.execute("SELECT tea_house_id,source_name FROM place_sources ORDER BY tea_house_id,source_name"):
        if brand_for(r["source_name"]):
            sources.setdefault(r["tea_house_id"], []).append(r["source_name"])

    for r in conn.execute("SELECT tea_house_id,name_ko,name_en,category,district FROM tea_houses ORDER BY tea_house_id"):
        row = dict(r)
        sid = row["tea_house_id"]
        # Never exclude based on a provider alias alone. An incorrect source
        # linkage might otherwise remove a different canonical venue.
        matches = [(brand_for(row[k]), row[k]) for k in ("name_ko", "name_en") if brand_for(row[k])]
        if not matches:
            if sid in sources:
                held.append({**row, "reason": "source_alias_only", "matched_source_names": sources[sid]})
            continue
        if len({x[0] for x in matches}) != 1:
            held.append({**row, "reason": "brand_conflict"})
            continue
        brand, matched_name = matches[0]
        if sid in excluded_by_id:
            existing = excluded_by_id[sid]
            if existing["brand_code"] != brand or existing["reason_code"] != REASON_CODE:
                held.append({**row, "reason": "existing_exclusion_differs"})
            continue
        proposed.append({**row, "brand_code": brand, "matched_name": matched_name,
                         "reason_code": REASON_CODE, "reason_ko": REASON_KO,
                         "reason_en": REASON, "rule_version": RULE_VERSION})
    total = conn.execute("SELECT COUNT(*) FROM tea_houses").fetchone()[0]
    projected = set(excluded_by_id) | {r["tea_house_id"] for r in proposed}
    active_pilot = [sid for sid in PILOT_IDS if sid not in projected and conn.execute(
        "SELECT 1 FROM tea_houses WHERE tea_house_id=?", (sid,)).fetchone()]
    return {"canonical_count": total, "existing_exclusions": list(excluded_by_id.values()),
            "proposed": proposed, "manual_review": held,
            "projected_in_scope_count": total-len(projected),
            "projected_pilot_ids": active_pilot}


def apply(conn, report):
    conn.execute("""CREATE TABLE IF NOT EXISTS recommendation_scope_exclusions (
        tea_house_id INTEGER PRIMARY KEY,
        brand_code TEXT NOT NULL,
        matched_name TEXT NOT NULL,
        reason_code TEXT NOT NULL,
        reason_ko TEXT NOT NULL,
        reason_en TEXT NOT NULL,
        rule_version TEXT NOT NULL,
        decided_at TEXT NOT NULL,
        FOREIGN KEY(tea_house_id) REFERENCES tea_houses(tea_house_id) ON DELETE RESTRICT
    ) STRICT""")
    conn.execute("""CREATE VIEW IF NOT EXISTS recommendation_scope_candidates AS
        SELECT h.* FROM tea_houses h WHERE NOT EXISTS (
            SELECT 1 FROM recommendation_scope_exclusions e WHERE e.tea_house_id=h.tea_house_id
        )""")
    stamp = datetime.now(timezone.utc).isoformat()
    for r in report["proposed"]:
        conn.execute("""INSERT INTO recommendation_scope_exclusions
            (tea_house_id,brand_code,matched_name,reason_code,reason_ko,reason_en,rule_version,decided_at)
            VALUES (?,?,?,?,?,?,?,?)""",
            (r["tea_house_id"],r["brand_code"],r["matched_name"],r["reason_code"],
             r["reason_ko"],r["reason_en"],r["rule_version"],stamp))
    actual = conn.execute("SELECT COUNT(*) FROM recommendation_scope_candidates").fetchone()[0]
    if actual != report["projected_in_scope_count"]:
        raise RuntimeError("Scope view count does not match expected exclusions")
    if conn.execute("SELECT COUNT(*) FROM tea_houses").fetchone()[0] != report["canonical_count"]:
        raise RuntimeError("Unexpected canonical count change")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--db", type=Path, default=DB)
    parser.add_argument("--output-dir", type=Path, default=OUT)
    args = parser.parse_args()
    if not args.db.is_file():
        raise FileNotFoundError(args.db)
    mode = "rw" if args.apply else "ro"
    args.output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output = args.output_dir / f"recommendation_scope_review_{stamp}.json"
    with closing(sqlite3.connect(args.db.resolve().as_uri()+"?mode="+mode, uri=True)) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        if args.apply:
            conn.execute("BEGIN IMMEDIATE")
        try:
            report = plan(conn)
            if args.apply:
                apply(conn, report)
            if [tuple(r) for r in conn.execute("PRAGMA integrity_check")] != [("ok",)]:
                raise RuntimeError("Integrity check failed")
            if conn.execute("PRAGMA foreign_key_check").fetchone():
                raise RuntimeError("Foreign key violations found")
            if args.apply:
                conn.commit()
        except BaseException:
            conn.rollback()
            raise
    report["mode"] = "applied" if args.apply else "dry_run"
    with output.open("x", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print("=== Recommendation scope exclusions ===")
    print("Canonical venues (preserved):", report["canonical_count"])
    print("Existing exclusions:",len(report["existing_exclusions"]))
    for r in report["proposed"]:
        print(f'{r["tea_house_id"]} | {r["matched_name"]} | {r["brand_code"]} | {r["reason_code"]}')
    print("New exclusions:",len(report["proposed"]))
    print("Alias-only/conflicting cases held:",len(report["manual_review"]))
    print("Projected in-scope candidates:",report["projected_in_scope_count"])
    print("Projected pilot size:",len(report["projected_pilot_ids"]))
    print("Canonical/source deletions: None")
    print("Integrity: ok; foreign key violations: 0")
    print("APPLIED: scope registry/view only" if args.apply else "DRY RUN: database unchanged")
    print("Review report:",output)


if __name__ == "__main__":
    main()
