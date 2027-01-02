"""Conservative, explicit approval batch for the reviewed TourAPI pilot.

Requires stage_tourapi_recommendation.py beside this module and its prior
--apply run. Default simulates changes in an in-memory copy. --apply writes
only the explicitly approved records. Verification here means matching the
captured original API response and venue; it is not live/current confirmation
or an Evaluation/Reviewer verdict.
"""
import argparse
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import sqlite3

if __package__:
    from . import stage_tourapi_recommendation as stage
else:
    import stage_tourapi_recommendation as stage

# Only complete coordinate pairs from the reviewed, venue-specific content.
# For venue 240, prefer food-service content over shopping content.
COORDS = {240: "3567063", 115: "2782690", 241: "2718865", 122: "130648"}
ATTRIBUTES = {
    "3567063": {"tea_centric_venue": "venue"},
    "4135915": {"dine_in_seating": "venue", "relaxed_stay": "venue"},
    "130648": {"onsite_cultural_activity": None, "quiet_environment": "venue"},
    "2969267": {"admission_fee": "venue_admission"},
    "4156031": {"group_seating": "venue"},
}
# Program names are descriptive internal labels, not claimed official titles.
PROGRAMS = {
    "2782690": [
        {"name": "tea class", "type": "unknown", "sources": ["experience_program"],
         "description": None, "reservation": "yes", "conditions": "Reservation required"},
    ],
    "2969267": [
        {"name": "basic tea tasting", "type": "tasting", "sources": ["tasting_program", "tasting_format"],
         "description": "Reported basic tasting: 3–4 teas; 60 minutes.",
         "reservation": "yes", "conditions": "Naver booking"},
        {"name": "tea class", "type": "unknown", "sources": ["experience_program"],
         "description": None, "reservation": "unknown", "conditions": None},
    ],
}


def now():
    return datetime.now(timezone.utc).isoformat()


def eligible(entry):
    identity = entry.get("identity_check", {})
    return (
        identity.get("name_matches_alias") is True
        and identity.get("building_matches") is True
        and entry.get("identity_status") in
        ("name_and_building_candidate_match", "multi_content_scope_review")
        and str(entry.get("content_type_id")) != "38"
    )


def original(conn, obs):
    row = conn.execute("""SELECT e.* FROM recommendation_evidence e
        JOIN recommendation_field_states s USING(field_state_id)
        WHERE s.tea_house_id=? AND s.field_name=?
          AND s.menu_item_id IS NULL AND s.program_id IS NULL AND s.attribute_id IS NULL
          AND e.source_type='tourapi' AND e.observed_value_json=? AND e.reference_note=?""",
        (obs["tea_house_id"], obs["field_name"], stage.js(obs["observed_value"]), stage.note(obs))).fetchone()
    if row is None or row["source_verification_status"] == "rejected" or row["branch_match_status"] == "mismatch":
        return None
    status = conn.execute("SELECT verification_status FROM recommendation_field_states WHERE field_state_id=?",
                          (row["field_state_id"],)).fetchone()[0]
    return None if status == "rejected" else row


def verify_original(conn, e):
    conn.execute("""UPDATE recommendation_evidence
        SET source_verification_status='verified', branch_match_status='matched',
            checked_at=COALESCE(checked_at,?), quote_verification_status=
              CASE WHEN quote IS NULL THEN 'not_applicable' ELSE quote_verification_status END
        WHERE recommendation_evidence_id=?""", (now(), e["recommendation_evidence_id"]))


def mark_state(conn, state_id):
    conn.execute("""UPDATE recommendation_field_states
        SET collection_status='collected', verification_status='verified',
            updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now')
        WHERE field_state_id=? AND verification_status!='rejected'""", (state_id,))


def target_state(conn, sid, field, target, target_id):
    if target not in ("program_id", "attribute_id"):
        raise ValueError("Invalid target")
    row = conn.execute(f"""SELECT field_state_id,verification_status FROM recommendation_field_states
        WHERE tea_house_id=? AND field_name=? AND {target}=?""", (sid, field, target_id)).fetchone()
    if row:
        if row["verification_status"] == "rejected":
            raise ValueError(f"Existing rejected target state: {sid}/{field}")
        state_id = row["field_state_id"]
    else:
        state_id = conn.execute(f"""INSERT INTO recommendation_field_states
            (tea_house_id,field_name,{target},collection_status,verification_status)
            VALUES (?,?,?,'collected','verified')""", (sid, field, target_id)).lastrowid
    mark_state(conn, state_id)
    return state_id


def link(conn, state_id, e):
    # Preserve exact raw locator and observation; no newly invented quotation.
    verify_original(conn, e)
    existing = conn.execute("""SELECT * FROM recommendation_evidence WHERE field_state_id=?
        AND source_type='tourapi' AND observed_value_json=? AND reference_note=?""",
        (state_id, e["observed_value_json"], e["reference_note"])).fetchone()
    if existing:
        if existing["source_verification_status"] == "rejected" or existing["branch_match_status"] == "mismatch":
            raise ValueError("Existing target evidence was rejected; manual review required")
        verify_original(conn, existing)
        return
    conn.execute("""INSERT INTO recommendation_evidence
        (field_state_id,observed_value_json,source_type,source_url,reference_note,collected_at,
         checked_at,source_verification_status,branch_match_status,quote_verification_status)
        VALUES (?,?, 'tourapi',?,?,?,?, 'verified','matched','not_applicable')""",
        (state_id, e["observed_value_json"], e["source_url"], e["reference_note"], e["collected_at"], now()))


def promote_coordinates(conn, sid, obs, counts):
    pair = {o["field_name"]: o for o in obs if o["field_name"] in ("latitude", "longitude")}
    if set(pair) != {"latitude", "longitude"}:
        counts["held_incomplete_coordinate_pair"] += 1
        return
    latitude, longitude = (pair[k]["observed_value"] for k in ("latitude", "longitude"))
    if not (37.4 <= latitude <= 37.75 and 126.75 <= longitude <= 127.25):
        counts["held_coordinate_outside_sanity_bounds"] += 1
        return
    row = conn.execute("SELECT latitude,longitude FROM tea_houses WHERE tea_house_id=?", (sid,)).fetchone()
    if not row:
        counts["held_missing_venue"] += 1
        return
    if row[0] is not None or row[1] is not None:
        counts["skipped_existing_coordinate_pair"] += 1
        return
    ev = [original(conn, pair[k]) for k in ("latitude", "longitude")]
    if any(e is None for e in ev):
        counts["held_coordinate_evidence_missing_or_rejected"] += 1
        return
    conn.execute("""UPDATE tea_houses SET latitude=?,longitude=?,
        updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now')
        WHERE tea_house_id=? AND latitude IS NULL AND longitude IS NULL""", (latitude, longitude, sid))
    for e in ev:
        verify_original(conn, e)
        mark_state(conn, e["field_state_id"])
    counts["coordinate_pairs_added"] += 1
    print(f"  coordinates: {sid} ({latitude}, {longitude})")


def promote_attribute(conn, o, scope, counts):
    e = original(conn, o)
    if e is None:
        counts["held_attribute_evidence_missing_or_rejected"] += 1
        return
    sid, field, value = o["tea_house_id"], o["field_name"], stage.js(o["observed_value"])
    if scope is None:
        scope = {"ceramics exhibition": "venue:ceramics_exhibition",
                 "tea culture objects exhibition": "venue:tea_objects_exhibition"}.get(o["observed_value"].get("type"))
        if scope is None:
            counts["held_attribute_scope_unknown"] += 1
            return
    row = conn.execute("""SELECT attribute_id,attribute_value_json FROM tea_house_attributes
        WHERE tea_house_id=? AND attribute_name=? AND scope_key=?""", (sid, field, scope)).fetchone()
    if row:
        if row["attribute_value_json"] is not None and stage.decode(row["attribute_value_json"]) != o["observed_value"]:
            counts["held_existing_attribute_conflict"] += 1
            return
        attribute_id = row["attribute_id"]
        if row["attribute_value_json"] is None:
            conn.execute("UPDATE tea_house_attributes SET attribute_value_json=?,updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE attribute_id=?",
                         (value, attribute_id))
            counts["attributes_filled"] += 1
        else:
            counts["attributes_reused"] += 1
    else:
        attribute_id = conn.execute("""INSERT INTO tea_house_attributes
            (tea_house_id,attribute_name,scope_key,attribute_value_json) VALUES (?,?,?,?)""",
            (sid, field, scope, value)).lastrowid
        counts["attributes_added"] += 1
    link(conn, target_state(conn, sid, "attribute_value_json", "attribute_id", attribute_id), e)
    print(f"  attribute: {sid} {field} [{scope}]")


def promote_program(conn, sid, plan, obs, counts):
    evidence = {}
    for field in plan["sources"]:
        matches = [o for o in obs if o["field_name"] == field]
        if len(matches) != 1:
            counts["held_program_observation_missing_or_ambiguous"] += 1
            return
        e = original(conn, matches[0])
        if e is None:
            counts["held_program_evidence_missing_or_rejected"] += 1
            return
        evidence[field] = e
    # Ensure factual details relied on by the curated plan still match raw data.
    if plan["name"] == "basic tea tasting":
        values = {o["field_name"]: o["observed_value"] for o in obs if o["field_name"] in plan["sources"]}
        if values["tasting_program"] != {"label":"basic tea tasting","tea_count_min":3,"tea_count_max":4} or values["tasting_format"] != {"program_label":"basic tea tasting","duration_minutes":60,"booking_channel":"Naver"}:
            counts["held_program_changed"] += 1
            return
    rows = conn.execute("SELECT * FROM tea_experience_programs WHERE tea_house_id=? AND program_name=?",
                        (sid, plan["name"])).fetchall()
    if len(rows) > 1:
        counts["held_duplicate_program"] += 1
        return
    wanted = {"program_type": plan["type"], "description": plan["description"],
              "reservation_available": plan["reservation"], "reservation_conditions": plan["conditions"]}
    if rows:
        row = rows[0]
        if any(row[k] != v for k,v in wanted.items()):
            counts["held_existing_program_difference"] += 1
            return
        pid = row["program_id"]
        counts["programs_reused"] += 1
    else:
        pid = conn.execute("""INSERT INTO tea_experience_programs
            (tea_house_id,program_name,program_type,description,reservation_available,reservation_conditions)
            VALUES (?,?,?,?,?,?)""", (sid, plan["name"], *wanted.values())).lastrowid
        counts["programs_added"] += 1
    first = evidence[plan["sources"][0]]
    booking = evidence.get("tasting_format", first)
    field_links = {"program_name": [first]}
    if plan["type"] != "unknown":
        field_links["program_type"] = [first]
    if plan["description"]:
        field_links["description"] = list(evidence.values())
    if plan["reservation"] != "unknown":
        field_links["reservation_available"] = [booking]
    if plan["conditions"]:
        field_links["reservation_conditions"] = [booking]
    for field, links in field_links.items():
        state_id = target_state(conn, sid, field, "program_id", pid)
        for e in links:
            link(conn, state_id, e)
    print(f"  program: {sid} {plan['name']} (availability unknown; price unknown)")


def run(conn, entries):
    counts = Counter()
    for (sid, cid), parts in entries.items():
        if COORDS.get(sid) != cid and cid not in ATTRIBUTES and cid not in PROGRAMS:
            continue
        if not eligible(parts[2]):
            counts["held_identity_or_scope_review"] += 1
            print(f"  HELD: {sid} {cid} identity/scope")
            continue
        obs = list(stage.observations(*parts))
        if COORDS.get(sid) == cid:
            promote_coordinates(conn, sid, obs, counts)
        for o in obs:
            if o["field_name"] in ATTRIBUTES.get(cid, {}):
                promote_attribute(conn, o, ATTRIBUTES[cid][o["field_name"]], counts)
        for plan in PROGRAMS.get(cid, []):
            promote_program(conn, sid, plan, obs, counts)
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--db", type=Path, default=stage.DB)
    parser.add_argument("--raw-dir", type=Path, default=stage.RAW)
    args = parser.parse_args()
    if not args.db.is_file():
        raise FileNotFoundError(args.db)
    entries = stage.latest_entries(args.raw_dir.glob("tourapi_recommendation_pilot_*.json"))
    if not entries:
        raise RuntimeError("No matching API records")
    mode = "rw" if args.apply else "ro"
    with closing(sqlite3.connect(args.db.resolve().as_uri() + "?mode=" + mode, uri=True)) as src:
        if args.apply:
            work = src
        else:
            work = sqlite3.connect(":memory:")
            src.backup(work)
        try:
            work.execute("PRAGMA foreign_keys=ON")
            work.row_factory = sqlite3.Row
            work.execute("BEGIN IMMEDIATE")
            counts = run(work, entries)
            if [tuple(r) for r in work.execute("PRAGMA integrity_check")] != [("ok",)]:
                raise RuntimeError("Integrity check failed")
            violations = work.execute("PRAGMA foreign_key_check").fetchall()
            if violations:
                raise RuntimeError(f"Foreign key violations: {len(violations)}")
            print("\n=== Reviewed TourAPI pilot promotion ===")
            for key, n in sorted(counts.items()):
                print(f"{key}: {n}")
            for table in ("tea_menu_items", "tea_experience_programs", "tea_house_attributes",
                          "recommendation_field_states", "recommendation_evidence"):
                print(f"{table}: {work.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]}")
            print("Integrity: ok; foreign key violations: 0")
            if args.apply:
                work.commit()
                print("APPLIED: approved subset only; freshness remains unchecked")
            else:
                work.rollback()
                print("DRY RUN: original database unchanged")
        except BaseException:
            work.rollback()
            raise
        finally:
            if work is not src:
                work.close()


if __name__ == "__main__":
    main()
