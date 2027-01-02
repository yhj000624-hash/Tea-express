"""Build and dry-run pilot spatial facts. No network or persistent DB writes."""
import argparse
import csv
import hashlib
import json
import math
import sqlite3
from collections import Counter
from pathlib import Path

DB = "data_pipeline/database/tea_express_recommendation_v1.db"
DATA = "data_pipeline/data/processed"
PILOTS = {240, 90, 247, 115, 241, 244, 74, 242, 122, 246, 83, 243,
          50, 55, 79, 91, 119, 186, 68, 62, 151, 61, 18, 63}
ATTRIBUTION = "© openrouteservice by HeiGIT | Data from OpenStreetMap"
LICENSE = "https://creativecommons.org/licenses/by-sa/4.0/"
TERMS = "https://account.heigit.org/info/tos"
# Previously reviewed official source links. These are review candidates, not
# fresh confirmations of entrance access or current operating status.
SITE = {
    (74, "130278"): ("shared_site", "https://korean.visitseoul.net/area/경인미술관/KOP002011"),
    (243, "231977"): ("shared_complex", "https://museum.ddm.go.kr/guide/guide2.php"),
    (243, "2692910"): ("shared_complex", "https://museum.ddm.go.kr/guide/guide2.php"),
    (55, "2773303"): ("shared_building", "https://www.osulloc.com/kr/ko/store-introduction/yongsan"),
    (91, "1934593"): ("shared_museum_site", "https://www.mmca.go.kr/seoul/facilityInfo/osulloc.do"),
}
TABLES = ("tea_house_attributes", "recommendation_field_states", "recommendation_evidence")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def dump(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def key(row):
    return int(row["tea_house_id"]), row["destination_content_id"]


def unique(rows, key_fn):
    result = {}
    for row in rows:
        k = key_fn(row)
        require(k not in result, f"Duplicate input key: {k}")
        result[k] = row
    return result


def near(a, b):
    return math.isclose(float(a), float(b), abs_tol=1e-8, rel_tol=0)


def number(value):
    result = float(value)
    require(math.isfinite(result) and result >= 0, f"Invalid metric: {value}")
    return result


def fact(row, name, value, source_type, url, note, collected_at=None):
    return dict(tea_house_id=int(row["tea_house_id"]), name_ko=row["name_ko"],
                destination_name=row["destination_name"], attribute_name=name,
                scope_key="tourapi:" + row["destination_content_id"], value=value,
                source_type=source_type, source_url=url, reference_note=note,
                collected_at=collected_at, review_status="pending_review")


def build(repo, db):
    data = repo / DATA
    queue = unique(read_csv(data / "pilot_walking_route_queue.csv"), key)
    same = unique(read_csv(data / "pilot_same_building_review.csv"), key)
    routes = unique(read_csv(data / "pilot_walking_route_results.csv"), key)
    catalog = unique(read_csv(data / "tourapi_seoul_extended_candidates.csv"),
                     lambda r: r["source_place_id"])
    require(len(queue) == 37 and len(same) == 5, "Unexpected pilot input counts")
    require(set(queue) == set(routes), "Route results do not match queue")
    require(not set(queue) & set(same) and set(same) == set(SITE), "Same-site keys mismatch")
    db.row_factory = sqlite3.Row
    origins = {r["tea_house_id"]: r for r in db.execute(
        "SELECT tea_house_id,name_ko,latitude,longitude FROM recommendation_scope_candidates")}
    require(PILOTS <= origins.keys(), "Pilot scope mismatch")
    facts = []
    for k, row in {**queue, **same}.items():
        tid, cid = k
        require(tid in PILOTS, f"Not a pilot: {k}")
        origin, dest = origins[tid], catalog[cid]
        require(origin["name_ko"] == row["name_ko"] and
                near(origin["latitude"], row["origin_latitude"]) and
                near(origin["longitude"], row["origin_longitude"]), f"Origin changed: {k}")
        for a, b in (("destination_name", "name"), ("destination_address", "road_address"),
                     ("content_type_id", "content_type_id"), ("category_code", "category_code"),
                     ("source_collected_at", "collected_at"),
                     ("source_modified_at_raw", "source_modified_at")):
            require(row[a] == dest[b], f"Catalog mismatch {k}: {a}")
        for a, b in (("destination_latitude", "latitude"), ("destination_longitude", "longitude")):
            require(near(row[a], dest[b]), f"Catalog coordinate mismatch: {k}")
        require(row["candidate_type"] in {"walk_candidate", "culture_candidate"}, f"Type: {k}")
        distance = number(row["straight_line_m"])
        require(distance <= 500, f"Outside pilot radius: {k}")
        facts.append(fact(row, "nearby_destination", {
            "destination_content_id": cid, "name": dest["name"],
            "type": row["candidate_type"], "straight_line_m": distance,
            "address": dest["road_address"], "access_status": "unverified",
            "source_modified_at_raw": dest["source_modified_at"],
        }, "tourapi", row["source_url"],
            "Catalog point proximity; neither entrance access nor operating status verified. "
            "Catalog: " + row["source_file"], dest["collected_at"]))
        if k in same:
            relation, url = SITE[k]
            facts.append(fact(row, "cultural_venue", {
                "destination_content_id": cid, "name": dest["name"],
                "relationship": relation, "internal_access": "unverified",
            }, "official_website", url,
                "Previously reviewed site relationship; currentness and internal access unchecked."))
        else:
            route = routes[k]
            for field in ("name_ko", "destination_name", "candidate_type",
                          "origin_latitude", "origin_longitude", "destination_latitude",
                          "destination_longitude", "straight_line_m"):
                require(route[field] == row[field], f"Route queue mismatch {k}: {field}")
            require(route["http_status"] == "200" and
                    route["route_status"] == "route_returned_review" and
                    route["provider"] == "openrouteservice_by_heigit" and
                    route["profile"] == "foot-walking" and
                    route["attribution"] == ATTRIBUTION and
                    route["start_end_access_status"] == "entrances_unverified",
                    f"Route source/status mismatch: {k}")
            walking = number(route["walking_distance_m"])
            duration = number(route["walking_duration_s"])
            snap1, snap2 = (number(route[x]) for x in ("origin_snap_m", "destination_snap_m"))
            flags = []
            if max(snap1, snap2) >= 30:
                flags.append("endpoint_snap_at_least_30m")
            if walking < distance:
                flags.append("route_shorter_than_point_distance")
            if distance and walking / distance >= 2:
                flags.append("route_at_least_twice_point_distance")
            # This independent attribute carries only ORS metrics and their license.
            facts.append(fact(row, "walking_connection", {
                "destination_content_id": cid, "estimated_walking_m": walking,
                "estimated_walking_s": duration, "origin_snap_m": snap1,
                "destination_snap_m": snap2, "profile": route["profile"],
                "route_status": route["route_status"], "entrance_access": "unverified",
                "graph_date": route["provider_graph_date"], "quality_flags": flags,
                "attribution": ATTRIBUTION, "license": "CC-BY-SA-4.0",
                "license_url": LICENSE, "terms_url": TERMS,
                "processing": "numeric metrics selected; no geometry retained",
            }, "openrouteservice", route["endpoint"],
                "Estimated route between snapped coordinates; not independently verified. "
                + ATTRIBUTION + " | " + LICENSE, route["requested_at"]))
    require(len(facts) == 84, "Unexpected fact count")
    return facts


def counts(db):
    return {t: db.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in TABLES}


def check(db):
    require([tuple(r) for r in db.execute("PRAGMA integrity_check")] == [("ok",)],
            "Integrity check failed")
    require(not db.execute("PRAGMA foreign_key_check").fetchall(), "Foreign key check failed")


def simulate(db, facts):
    stat = Counter()
    for f in facts:
        tid, name, scope = f["tea_house_id"], f["attribute_name"], f["scope_key"]
        value = dump(f["value"])
        row = db.execute("SELECT attribute_id,attribute_value_json FROM tea_house_attributes "
                         "WHERE tea_house_id=? AND attribute_name=? AND scope_key=?",
                         (tid, name, scope)).fetchone()
        if row:
            aid = row[0]
            require(json.loads(row[1]) == f["value"], f"Existing attribute conflict: {(tid,name,scope)}")
            stat["existing_attribute"] += 1
        else:
            aid = db.execute("INSERT INTO tea_house_attributes "
                             "(tea_house_id,attribute_name,scope_key,attribute_value_json) VALUES (?,?,?,?)",
                             (tid, name, scope, value)).lastrowid
            stat["inserted_attribute"] += 1
        row = db.execute("SELECT field_state_id FROM recommendation_field_states "
                         "WHERE tea_house_id=? AND attribute_id=? AND field_name=?",
                         (tid, aid, name)).fetchone()
        if row:
            sid = row[0]
            stat["existing_state"] += 1
        else:
            sid = db.execute("INSERT INTO recommendation_field_states "
                             "(tea_house_id,attribute_id,field_name,collection_status,verification_status) "
                             "VALUES (?,?,?,'collected','unverified')", (tid, aid, name)).lastrowid
            stat["inserted_state"] += 1
        evidence = db.execute("SELECT observed_value_json,source_type,source_url,reference_note,collected_at "
                              "FROM recommendation_evidence WHERE field_state_id=?", (sid,)).fetchall()
        identity = (f["source_type"], f["source_url"], f["reference_note"], f["collected_at"])
        if any(json.loads(e[0]) == f["value"] and tuple(e)[1:] == identity for e in evidence):
            stat["existing_evidence"] += 1
        else:
            db.execute("INSERT INTO recommendation_evidence "
                       "(field_state_id,observed_value_json,source_type,source_url,reference_note,collected_at,"
                       "source_verification_status,quote_verification_status) "
                       "VALUES (?,?,?,?,?,?,'unverified','not_applicable')",
                       (sid, value, *identity))
            stat["inserted_evidence"] += 1
    return dict(stat)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["stage", "dry-run"])
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--review", type=Path, default=Path(DATA) / "pilot_spatial_review.json")
    args = parser.parse_args()
    repo = args.repo.resolve()
    path = repo / DB
    review = repo / args.review
    original = hashlib.sha256(path.read_bytes()).hexdigest()
    with sqlite3.connect(path.as_uri() + "?mode=ro", uri=True) as src:
        facts = build(repo, src)
        print("Source reconstruction: PASS")
        print("Facts:", len(facts), dict(Counter(f["attribute_name"] for f in facts)))
        print("Pilot origins represented:", len({f["tea_house_id"] for f in facts}))
        print("Route warnings:", dict(Counter(flag for f in facts
              for flag in f["value"].get("quality_flags", []))))
        print("All facts remain pending review; no criterion evaluation.")
        if args.mode == "stage":
            require(review.suffix.lower() == ".json", "Review output must be JSON")
            review.parent.mkdir(parents=True, exist_ok=True)
            with review.open("x", encoding="utf-8") as out:
                json.dump(facts, out, ensure_ascii=False, indent=2, allow_nan=False)
            print("Review file:", review)
        else:
            require(json.loads(review.read_text(encoding="utf-8")) == facts,
                    "Review differs from source reconstruction")
            with sqlite3.connect(":memory:") as mem:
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
                print("First pass:", first)
                print("Second pass:", second)
                for t in TABLES:
                    print(f"{t}: {before[t]} -> {after[t]} (+{after[t]-before[t]})")
                print("Rollback / duplicate prevention / integrity / foreign keys: PASS")
    require(hashlib.sha256(path.read_bytes()).hexdigest() == original, "Original DB hash changed")
    print("Original DB SHA-256 unchanged: PASS")
    print("No API calls. No persistent DB changes. No promotion approval.")


if __name__ == "__main__":
    main()
