"""Reviewed building-level proxy coordinates; no API calls.
Dry run writes review JSON and CSV; --apply requires the unchanged JSON report.
Never infers venue-specific entrances, merges businesses, or changes license sources.
"""
import argparse
import csv
import json
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

if __package__:
    from . import backfill_license_coordinates as base
else:
    import backfill_license_coordinates as base

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/elevator_building_coordinates.csv"
SOURCE = "https://www.data.go.kr/data/15156424/fileData.do"
SOURCE_TYPE = "elevator_building_public_data"
# Explicitly reviewed candidate list, not a blanket rule for other venues.
ADDRESS_ONLY = {108, 109, 166}
CORROBORATED = {155, 207, 219, 236, 237}
HELD = {138, 153, 218, 229, 234}


def build_manifest(c, db, raw, license_review):
    license_m = json.loads(license_review.read_text(encoding="utf-8"))
    if Path(license_m["db"]).resolve() != db.resolve():
        raise ValueError("License report belongs to another database")
    if base.digest(Path(license_m["raw"])) != license_m["raw_sha256"]:
        raise ValueError("Original license CSV changed since review")
    prior = {r["tea_house_id"]: r for r in license_m["rows"]}
    venues = c.execute("""SELECT h.* FROM tea_houses h
        JOIN recommendation_scope_candidates s USING(tea_house_id)
        WHERE h.latitude IS NULL AND h.longitude IS NULL ORDER BY tea_house_id""").fetchall()
    needed = {base.building(v["road_address"]) for v in venues} - {None}
    raw_sha = base.digest(raw)
    matches = defaultdict(list)
    with raw.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not {"건물명","건물주소","경도","위도"}.issubset(reader.fieldnames or []):
            raise ValueError("Unexpected elevator CSV schema")
        for idx, row in enumerate(reader, 1):
            address = row["건물주소"]
            if not address.startswith("서울"):
                continue
            key = base.building(address)
            if key not in needed:
                continue
            pt = base.pair(row["위도"], row["경도"])
            if pt:
                matches[key].append(dict(record_number=idx, building_name=row["건물명"],
                    address=address, raw_lat=row["위도"], raw_lon=row["경도"], coordinates=list(pt)))
    if base.digest(raw) != raw_sha:
        raise RuntimeError("Raw file changed during audit")

    rows = []
    for v in venues:
        sid = v["tea_house_id"]
        old = prior.get(sid, {})
        key = base.building(v["road_address"])
        observed = matches.get(key, [])
        coords = {tuple(x["coordinates"]) for x in observed}
        r = dict(tea_house_id=sid, name=v["name_ko"], address=v["road_address"],
                 jibun=v["jibun_address"], matches=observed, coordinate_precision="building_level",
                 candidate=None, original_distance_m=None, additional_distance_m=None, verdict=None,
                 prior_license_verdict=old.get("verdict"))
        rows.append(r)
        if not observed:
            r["verdict"] = "no_building_match"
            continue
        if len(coords) != 1:
            r["verdict"] = "multiple_building_coordinates_review"
            continue
        pt = next(iter(coords))
        r["candidate"] = list(pt)
        for label in ("original", "additional"):
            prior_pt = old.get(label + "_wgs84")
            if prior_pt:
                r[label + "_distance_m"] = round(base.dist(pt, prior_pt), 6)
        if sid in HELD or sid not in ADDRESS_ONLY | CORROBORATED:
            r["verdict"] = "held_scope_or_coordinate_conflict"
            continue
        if old.get("name") != v["name_ko"] or old.get("canonical_address") != v["road_address"]:
            r["verdict"] = "venue_identity_changed"
            continue
        # The existing address must be backed by a linked source, rather than only a name match.
        ss = c.execute("SELECT * FROM place_sources WHERE tea_house_id=? ORDER BY source_record_id", (sid,)).fetchall()
        linked = [s for s in ss if base.building(s["source_address"]) == key]
        if not linked:
            r["verdict"] = "no_linked_matching_building"
            continue
        r["linked_source_record_ids"] = [s["source_record_id"] for s in linked]
        if sid == 166:
            licenses = [s for s in ss if s["provider"] == "seoul_license"]
            if len(licenses) != 2 or any(base.building(s["source_address"]) != key for s in licenses):
                r["verdict"] = "multiple_license_building_conflict"
                continue
        if sid in CORROBORATED:
            distances = [r[k] for k in ("original_distance_m","additional_distance_m") if r[k] is not None]
            if not distances or min(distances) > base.LIMIT_M:
                r["verdict"] = "no_close_license_coordinate"
                continue
        if any(s["source_latitude"] is not None or s["source_longitude"] is not None for s in ss):
            r["verdict"] = "existing_source_coordinate_review"
            continue
        issue = base.existing_state_issue(c, sid)
        if issue:
            r["verdict"] = issue
            continue
        if c.execute("SELECT 1 FROM tea_house_attributes WHERE tea_house_id=? AND attribute_name='coordinate_precision'", (sid,)).fetchone():
            r["verdict"] = "existing_precision_attribute_review"
            continue
        r["verdict"] = "ready_building_proxy"
    return dict(version=1, db=str(db.resolve()), raw=str(raw.resolve()), raw_sha256=raw_sha,
                license_review=str(license_review.resolve()), license_review_sha256=base.digest(license_review),
                source_type=SOURCE_TYPE, source_url=SOURCE, target_crs="EPSG:4326",
                rows=rows, decisions=dict(sorted(Counter(r["verdict"] for r in rows).items())))


def write_review(m, out):
    out.mkdir(parents=True, exist_ok=True)
    prefix = out / ("elevator_coordinate_review_" + base.stamp())
    jp, cp = prefix.with_suffix(".json"), prefix.with_suffix(".csv")
    with jp.open("x", encoding="utf-8") as f:
        json.dump(m, f, ensure_ascii=False, indent=2, allow_nan=False)
    cols = ("tea_house_id","name","address","jibun","candidate","coordinate_precision",
            "original_distance_m","additional_distance_m","prior_license_verdict","verdict","matches")
    with cp.open("x", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for row in m["rows"]:
            w.writerow({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v for k,v in row.items()})
    return jp, cp


def evidence(c, sid, field, value, note, now, attribute_id=None):
    if attribute_id is None:
        ss = base.states(c, sid, field)
    else:
        ss = []
    if ss:
        fid = ss[0]["field_state_id"]
        c.execute("""UPDATE recommendation_field_states SET collection_status='collected',
            verification_status='verified',conflict_status='unchecked',freshness_status='unchecked',
            applicability_status='applicable',updated_at=? WHERE field_state_id=?""", (now,fid))
    else:
        fid = c.execute("""INSERT INTO recommendation_field_states
            (tea_house_id,attribute_id,field_name,collection_status,verification_status,
             conflict_status,freshness_status,applicability_status)
            VALUES (?,?,?,'collected','verified','unchecked','unchecked','applicable')""",
            (sid,attribute_id,field)).lastrowid
    # Verified building observation, but not independent confirmation of the tenant/branch.
    c.execute("""INSERT INTO recommendation_evidence
        (field_state_id,observed_value_json,source_type,source_url,reference_note,checked_at,
         source_verification_status,branch_match_status,quote_verification_status)
        VALUES (?,?,?,?,?,?,'verified','uncertain','not_applicable')""",
        (fid,json.dumps(value,ensure_ascii=False),SOURCE_TYPE,SOURCE,note,now))


def integrate(c, m):
    count=0
    now=base.utc()
    for r in m["rows"]:
        if r["verdict"] != "ready_building_proxy":
            continue
        sid=r["tea_house_id"]; lat,lon=r["candidate"]
        note=json.dumps(dict(method="building_address_proxy",coordinate_precision="building_level",
            raw_file=Path(m["raw"]).name, raw_sha256=m["raw_sha256"],
            license_review_sha256=m["license_review_sha256"], review=r,
            limitation="Building location only. No venue entrance, internal floor, current operation, or public access verified."),
            ensure_ascii=False,sort_keys=True)
        if c.execute("""UPDATE tea_houses SET latitude=?,longitude=?,updated_at=?
            WHERE tea_house_id=? AND latitude IS NULL AND longitude IS NULL""",
            (lat,lon,now,sid)).rowcount != 1:
            raise RuntimeError("Canonical coordinate changed")
        aid=c.execute("""INSERT INTO tea_house_attributes
            (tea_house_id,attribute_name,scope_key,attribute_value_json)
            VALUES (?,'coordinate_precision','venue','"building_level"')""", (sid,)).lastrowid
        for field,value in (("latitude",lat),("longitude",lon)):
            evidence(c,sid,field,value,note,now)
        evidence(c,sid,"attribute_value_json","building_level",note,now,aid)
        count+=1
    base.check_db(c)
    return count


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db",type=Path,default=base.DB)
    p.add_argument("--raw",type=Path,default=RAW)
    p.add_argument("--license-review",type=Path,required=True)
    p.add_argument("--output-dir",type=Path,default=base.OUT)
    p.add_argument("--apply",action="store_true")
    p.add_argument("--review-report",type=Path)
    a=p.parse_args()
    if a.apply != bool(a.review_report):
        p.error("--apply and --review-report must be used together")
    with closing(base.open_db(a.db)) as c:
        base.check_db(c)
        m=build_manifest(c,a.db,a.raw,a.license_review)
        print(json.dumps(m["decisions"],indent=2))
        for r in m["rows"]:
            print(r["tea_house_id"],r["name"],"|",r["verdict"],"|",r["candidate"])
        if not a.apply:
            jp,cp=write_review(m,a.output_dir)
            print("Review JSON:",jp)
            print("Review CSV:",cp)
            print("DRY RUN: database unchanged | API requests: 0")
            return
    approved=json.loads(a.review_report.read_text(encoding="utf-8"))
    if approved != m:
        raise RuntimeError("Audit differs from approved report; rerun dry run")
    if not m["decisions"].get("ready_building_proxy"):
        print("No eligible building proxies")
        return
    backup=a.db.with_name(a.db.stem+"_before_elevator_coords_"+base.stamp()+".db")
    with closing(base.open_db(a.db,write=True)) as c:
        version=c.execute("PRAGMA data_version").fetchone()[0]
        with closing(sqlite3.connect(backup)) as dst:
            c.backup(dst); base.check_db(dst)
        c.execute("BEGIN IMMEDIATE")
        try:
            if c.execute("PRAGMA data_version").fetchone()[0]!=version or build_manifest(c,a.db,a.raw,a.license_review)!=approved:
                raise RuntimeError("Database or files changed since approval")
            n=integrate(c,approved)
            c.commit()
        except BaseException:
            c.rollback(); raise
    print("APPLIED building-level coordinate pairs:",n)
    print("Backup:",backup)
    print("Integrity: ok | Foreign key violations: 0 | API requests: 0")


if __name__=="__main__":
    main()
