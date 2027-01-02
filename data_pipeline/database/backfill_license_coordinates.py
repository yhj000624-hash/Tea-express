"""Audit and backfill missing coordinates using an already collected license CSV.

Default: read-only audit + JSON/CSV review files. No API requests.
Apply only after reviewing the JSON plan: --apply --review-report PATH.
Never replaces an existing canonical coordinate or merges venues.
Verification means traceable source/identity checks, not live operations.
"""
import argparse
import csv
import hashlib
import json
import math
import re
import sqlite3
import unicodedata
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

import pyproj
from pyproj import Geod, Transformer

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "database/tea_express_recommendation_v1.db"
RAW = ROOT / "data/raw/seoul_rest_licenses.csv"
OUT = ROOT / "data/processed"
SOURCE_URL = "https://data.seoul.go.kr/dataList/OA-23059/S/1/datasetView.do"
LIMIT_M = 30.0
INVALID = re.compile(r"[\udc80-\udcff]")
FIELDS = ("개방자치단체코드", "관리번호", "사업장명", "도로명주소", "지번주소",
          "좌표정보(X)", "좌표정보(Y)", "X좌표", "Y좌표")
TRANSFORMS = (Transformer.from_crs(5174, 4326, always_xy=True),
              Transformer.from_crs(5179, 4326, always_xy=True))
GEOD = Geod(ellps="WGS84")


def stamp():
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")


def utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def norm(s):
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", s or "")).casefold()


def addr_norm(s):
    # Preserve meaningful hyphens, building numbers, floor/unit punctuation.
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", s or "")).casefold()


def building(s):
    m = re.search(r"([가-힣]+구)\s+([가-힣0-9·.\-]+(?:로|길))\s*(\d+(?:-\d+)?)", s or "")
    return tuple(addr_norm(v) for v in m.groups()) if m else None


def pair(lat, lon):
    try:
        lat, lon = float(lat), float(lon)
        if math.isfinite(lat) and math.isfinite(lon) and 37.4 <= lat <= 37.75 and 126.75 <= lon <= 127.25:
            return (lat, lon)
    except (TypeError, ValueError, OverflowError):
        pass
    return None


def convert(t, x, y):
    try:
        x, y = float(x), float(y)
        if not (math.isfinite(x) and math.isfinite(y)) or (x, y) == (0, 0):
            return None
        lon, lat = t.transform(x, y, errcheck=True)
        return pair(lat, lon)
    except (TypeError, ValueError, OverflowError, pyproj.exceptions.ProjError):
        return None


def dist(a, b):
    return GEOD.inv(a[1], a[0], b[1], b[0])[2]


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def open_db(path, write=False):
    if not path.is_file():
        raise FileNotFoundError(path)
    c = sqlite3.connect(path.resolve().as_uri() + ("?mode=rw" if write else "?mode=ro"), uri=True)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c


def check_db(c):
    if [r[0] for r in c.execute("PRAGMA integrity_check")] != ["ok"]:
        raise RuntimeError("Integrity check failed")
    if c.execute("PRAGMA foreign_key_check").fetchone():
        raise RuntimeError("Foreign key violations")


def raw_records(path, keys):
    found = defaultdict(list)
    with path.open(encoding="cp949", errors="surrogateescape", newline="") as f:
        reader = csv.DictReader(f)
        if not set(FIELDS).issubset(reader.fieldnames or []):
            raise ValueError("CSV headers do not match the reviewed license snapshot")
        for record_number, row in enumerate(reader, 1):
            key = ":".join((row.get(k) or "").strip() for k in FIELDS[:2])
            if key not in keys:
                continue
            bad = any(INVALID.search(v) for v in row.values() if isinstance(v, str))
            # Never include malformed characters in output or use them as evidence.
            found[key].append((record_number, None if bad else {k: row.get(k) for k in FIELDS}))
    return found


def states(c, sid, field):
    return c.execute("""SELECT * FROM recommendation_field_states WHERE tea_house_id=?
        AND field_name=? AND menu_item_id IS NULL AND program_id IS NULL AND attribute_id IS NULL""",
        (sid, field)).fetchall()


def existing_state_issue(c, sid):
    for field in ("latitude", "longitude"):
        ss = states(c, sid, field)
        if len(ss) > 1:
            return "duplicate_recommendation_states"
        if ss:
            st = ss[0]
            if st["verification_status"] != "unverified" or st["conflict_status"] in ("conflicting", "resolved"):
                return "existing_reviewed_or_conflicting_state"
            if c.execute("SELECT 1 FROM recommendation_evidence WHERE field_state_id=? LIMIT 1",
                         (st["field_state_id"],)).fetchone():
                return "existing_recommendation_evidence_review"
    if c.execute("SELECT 1 FROM detail_evidence WHERE tea_house_id=? AND field_name IN ('latitude','longitude') LIMIT 1", (sid,)).fetchone():
        return "existing_detail_coordinate_evidence_review"
    return None


def plan(c, raw):
    venues = c.execute("""SELECT h.* FROM tea_houses h
        JOIN recommendation_scope_candidates s USING(tea_house_id)
        ORDER BY h.tea_house_id""").fetchall()
    if len({v["tea_house_id"] for v in venues}) != len(venues):
        raise RuntimeError("Scope view contains duplicate venue IDs")
    sources = defaultdict(list)
    for s in c.execute("""SELECT p.* FROM place_sources p
        JOIN recommendation_scope_candidates s USING(tea_house_id)
        ORDER BY p.source_record_id"""):
        sources[s["tea_house_id"]].append(s)
    keys = {s["source_place_id"] for ss in sources.values() for s in ss if s["provider"] == "seoul_license"}
    found = raw_records(raw, keys)
    rows = []
    for v in venues:
        sid = v["tea_house_id"]
        ss = [s for s in sources[sid] if s["provider"] == "seoul_license"]
        current = pair(v["latitude"], v["longitude"])
        r = dict(tea_house_id=sid, name=v["name_ko"], canonical_address=v["road_address"],
                 canonical_jibun=v["jibun_address"], current_lat=v["latitude"], current_lon=v["longitude"],
                 source_record_id=None, source_place_id=None, raw=None, raw_record_number=None,
                 original_wgs84=None, additional_wgs84=None, dual_distance_m=None,
                 candidate_lat=None, candidate_lon=None, existing_distance_m=None,
                 verdict=None)
        rows.append(r)
        if not ss:
            r["verdict"] = "no_license_link"
            continue
        if len(ss) != 1:
            r["verdict"] = "multiple_license_links_review"
            continue
        s = ss[0]
        r.update(source_record_id=s["source_record_id"], source_place_id=s["source_place_id"],
                 source_name=s["source_name"], source_address=s["source_address"],
                 source_url=s["source_url"] or SOURCE_URL)
        matches = found.get(s["source_place_id"], [])
        if len(matches) != 1 or matches[0][1] is None:
            r["verdict"] = "raw_id_missing_duplicate_or_encoding_issue"
            continue
        number, raw_row = matches[0]
        r.update(raw_record_number=number, raw=raw_row)
        a = convert(TRANSFORMS[0], raw_row["좌표정보(X)"], raw_row["좌표정보(Y)"])
        b = convert(TRANSFORMS[1], raw_row["X좌표"], raw_row["Y좌표"])
        r.update(original_wgs84=list(a) if a else None, additional_wgs84=list(b) if b else None)
        if a or b:
            r["candidate_lat"], r["candidate_lon"] = a or b
        if a and b:
            d = dist(a, b)
            r["dual_distance_m"] = round(d, 6)
            if d > LIMIT_M:
                r["verdict"] = "dual_coordinate_conflict"
                continue
        if not (a or b):
            r["verdict"] = "no_valid_raw_pair"
            continue
        if not norm(raw_row["사업장명"]) or norm(raw_row["사업장명"]) != norm(s["source_name"]):
            r["verdict"] = "source_name_mismatch"
            continue
        if norm(v["name_ko"]) != norm(s["source_name"]):
            r["verdict"] = "canonical_name_alias_review"
            continue
        raw_addresses = {addr_norm(raw_row[k]) for k in ("도로명주소", "지번주소")} - {""}
        if not addr_norm(s["source_address"]) or addr_norm(s["source_address"]) not in raw_addresses:
            r["verdict"] = "source_address_mismatch_or_missing"
            continue
        cb, rb = building(v["road_address"]), building(raw_row["도로명주소"])
        if cb and rb and cb != rb:
            r["verdict"] = "canonical_building_conflict"
            continue
        # Exact full road or jibun match, rather than same-building alone.
        if not ({addr_norm(v["road_address"]), addr_norm(v["jibun_address"])} - {""}) & raw_addresses:
            r["verdict"] = "canonical_address_review"
            continue
        if current:
            d = dist(current, a or b)
            r["existing_distance_m"] = round(d, 6)
            r["verdict"] = "existing_coordinate_conflict" if d > LIMIT_M else "existing_coordinate_consistent"
            continue
        if v["latitude"] is not None or v["longitude"] is not None:
            r["verdict"] = "existing_invalid_or_partial_pair_review"
            continue
        # Single-coordinate cases are held; EPSG:5179 is a tested hypothesis, not a fully confirmed source spec.
        if not (a and b):
            r["verdict"] = "single_coordinate_review"
            continue
        issue = None
        for other in sources[sid]:
            lat, lon = other["source_latitude"], other["source_longitude"]
            if lat is None and lon is None:
                continue
            p = pair(lat, lon)
            if not p or dist(a, p) > LIMIT_M:
                issue = "existing_source_coordinate_conflict"
                break
        if issue or (issue := existing_state_issue(c, sid)):
            r["verdict"] = issue
            continue
        r["verdict"] = "ready"
    return rows


def summary(rows):
    counts = dict(sorted(Counter(r["verdict"] for r in rows).items()))
    before = sum(pair(r["current_lat"], r["current_lon"]) is not None for r in rows)
    return dict(in_scope=len(rows), valid_before=before, missing_before=len(rows)-before,
                ready=counts.get("ready", 0), projected_valid=before+counts.get("ready", 0),
                decisions=counts)


def manifest(c, db, raw):
    before = digest(raw)
    rows = plan(c, raw)
    if before != digest(raw):
        raise RuntimeError("Raw CSV changed during audit")
    return dict(version=1, db=str(db.resolve()), raw=str(raw.resolve()), raw_sha256=before,
                original_crs="EPSG:5174", additional_crs_hypothesis="EPSG:5179",
                target_crs="EPSG:4326", pyproj_version=pyproj.__version__,
                max_distance_m=LIMIT_M, rows=rows, summary=summary(rows))


def write_report(m, out):
    out.mkdir(parents=True, exist_ok=True)
    prefix = out / ("license_coordinate_review_" + stamp())
    jp, cp = prefix.with_suffix(".json"), prefix.with_suffix(".csv")
    with jp.open("x", encoding="utf-8") as f:
        json.dump(m, f, ensure_ascii=False, indent=2, allow_nan=False)
    cols = ("tea_house_id", "name", "canonical_address", "canonical_jibun", "source_record_id",
            "source_place_id", "source_name", "source_address", "source_url", "raw_record_number",
            "current_lat", "current_lon", "candidate_lat", "candidate_lon", "original_wgs84",
            "additional_wgs84", "dual_distance_m", "existing_distance_m", "verdict", "raw")
    with cp.open("x", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for row in m["rows"]:
            w.writerow({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v
                        for k, v in row.items()})
    return jp, cp


def integrate(c, m):
    now = utc()
    ready = [r for r in m["rows"] if r["verdict"] == "ready"]
    for r in ready:
        sid, rid = r["tea_house_id"], r["source_record_id"]
        lat, lon = r["candidate_lat"], r["candidate_lon"]
        note = json.dumps(dict(
            method="offline_license_coordinate_conversion", raw_file=Path(m["raw"]).name,
            raw_sha256=m["raw_sha256"], raw_record_number=r["raw_record_number"],
            source_place_id=r["source_place_id"], original=r["raw"],
            original_crs=m["original_crs"], additional_crs_hypothesis=m["additional_crs_hypothesis"],
            target_crs=m["target_crs"], pyproj_version=m["pyproj_version"],
            original_wgs84=r["original_wgs84"], additional_wgs84=r["additional_wgs84"],
            dual_distance_m=r["dual_distance_m"], selected="original_epsg5174",
            verification="source ID, normalized names, exact address, and consistent dual coordinates; not live confirmation"
        ), ensure_ascii=False, sort_keys=True)
        if c.execute("""UPDATE tea_houses SET latitude=?,longitude=?,updated_at=?
            WHERE tea_house_id=? AND latitude IS NULL AND longitude IS NULL""",
            (lat, lon, now, sid)).rowcount != 1:
            raise RuntimeError("Canonical coordinate changed")
        c.execute("""UPDATE place_sources SET source_latitude=?,source_longitude=?
            WHERE source_record_id=? AND tea_house_id=? AND source_latitude IS NULL AND source_longitude IS NULL""",
            (lat, lon, rid, sid))
        for field, value in (("latitude", lat), ("longitude", lon)):
            eid = c.execute("""INSERT INTO detail_evidence
                (tea_house_id,source_record_id,field_name,observed_value,source_type,source_url,reference_note,checked_at)
                VALUES (?,?,?,?,'seoul_license',?,?,?)""",
                (sid, rid, field, str(value), r["source_url"], note, now)).lastrowid
            ss = states(c, sid, field)
            if ss:
                fid = ss[0]["field_state_id"]
                c.execute("""UPDATE recommendation_field_states SET collection_status='collected',
                    verification_status='verified', conflict_status='no_known_conflict',
                    applicability_status='applicable', updated_at=? WHERE field_state_id=?""", (now, fid))
            else:
                fid = c.execute("""INSERT INTO recommendation_field_states
                    (tea_house_id,field_name,collection_status,verification_status,conflict_status,applicability_status)
                    VALUES (?,?,'collected','verified','no_known_conflict','applicable')""", (sid, field)).lastrowid
            c.execute("""INSERT INTO recommendation_evidence
                (field_state_id,observed_value_json,source_type,source_url,reference_note,checked_at,
                 source_verification_status,branch_match_status,quote_verification_status,legacy_evidence_id)
                VALUES (?,?,'seoul_license',?,?,?,'verified','matched','not_applicable',?)""",
                (fid, json.dumps(value, allow_nan=False), r["source_url"], note, now, eid))
    check_db(c)
    return len(ready)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db", type=Path, default=DB)
    p.add_argument("--raw", type=Path, default=RAW)
    p.add_argument("--output-dir", type=Path, default=OUT)
    p.add_argument("--apply", action="store_true")
    p.add_argument("--review-report", type=Path)
    args = p.parse_args()
    if args.apply != bool(args.review_report):
        p.error("--apply and --review-report must be used together")
    with closing(open_db(args.db)) as c:
        check_db(c)
        m = manifest(c, args.db, args.raw)
        print(json.dumps(m["summary"], indent=2))
        if not args.apply:
            jp, cp = write_report(m, args.output_dir)
            print("Review JSON:", jp)
            print("Review CSV:", cp)
            print("API requests: 0 | Database modifications: None")
            print("DRY RUN: only review files created")
            return
    approved = json.loads(args.review_report.read_text(encoding="utf-8"))
    if approved != m:
        raise RuntimeError("Review does not match current DB/raw audit; run a new dry run")
    if not m["summary"]["ready"]:
        print("No eligible coordinates; database unchanged")
        return
    backup = args.db.with_name(args.db.stem + "_before_license_coords_" + stamp() + ".db")
    with closing(open_db(args.db, write=True)) as c:
        version = c.execute("PRAGMA data_version").fetchone()[0]
        with closing(sqlite3.connect(backup)) as dst:
            c.backup(dst)
            check_db(dst)
        c.execute("BEGIN IMMEDIATE")
        try:
            if c.execute("PRAGMA data_version").fetchone()[0] != version:
                raise RuntimeError("Database changed during backup; run again")
            if manifest(c, args.db, args.raw) != approved:
                raise RuntimeError("Audit changed since approval; run again")
            n = integrate(c, approved)
            c.commit()
        except BaseException:
            c.rollback()
            raise
    print("APPLIED coordinate pairs:", n)
    print("Backup:", backup)
    print("Integrity: ok | Foreign key violations: 0")
    print("API requests: 0")


if __name__ == "__main__":
    main()
