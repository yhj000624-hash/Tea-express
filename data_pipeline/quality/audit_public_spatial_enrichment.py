"""Build review queues for public-data coordinates and nearby tourism context.

Read-only recommendation_v1 DB + local raw files. Does not promote values,
call network services, or label destinations as walkable.
"""
import argparse
import csv
import json
import math
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "database/tea_express_recommendation_v1.db"
RAW = ROOT / "data/raw"
OUT = ROOT / "data/processed"
PILOT = {240, 90, 247, 115, 241, 244, 74, 79, 242, 122, 246, 83,
         91, 119, 186, 68, 243, 62, 50, 151, 55, 61, 18, 63}
PUBLIC = {"sbiz_public_data", "visitseoul", "tourapi", "seoul_license"}
CONTEXT_TYPES = {"12": "tourist_attraction_review", "14": "cultural_facility_review",
                 "15": "event_review", "28": "leisure_review",
                 "38": "shopping_review", "39": "food_review", "32": "lodging_review"}
from data_pipeline.experiments.collect_tourapi_recommendation_pilot import building_key


def pair(lat, lng):
    try:
        lat, lng = float(lat), float(lng)
        if math.isfinite(lat) and math.isfinite(lng) and 37.3 < lat < 37.8 and 126.7 < lng < 127.3:
            return lat, lng
    except (ValueError, TypeError, OverflowError):
        pass
    return None


def distance(a, b):
    lat1, lng1, lat2, lng2 = map(math.radians, (*a, *b))
    x = math.sin((lat2-lat1)/2)**2 + math.cos(lat1)*math.cos(lat2)*math.sin((lng2-lng1)/2)**2
    return 6371000 * 2 * math.asin(math.sqrt(min(1, max(0, x))))


def write(path, fields, rows):
    with path.open("x", encoding="utf-8-sig", newline="") as file:
        w = csv.DictWriter(file, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def sbiz_rows(raw, ids):
    """Use exact provider IDs; only inspect a local Seoul file if present."""
    path = raw / "sbiz_seoul.csv"
    if not path.is_file():
        print("SBIZ local file not found; source-record audit still available.")
        return {}
    required = {"상가업소번호", "도로명주소", "위도", "경도"}
    for encoding in ("utf-8-sig", "cp949"):
        try:
            result = defaultdict(list)
            with path.open(encoding=encoding, newline="") as file:
                reader = csv.DictReader(file)
                if not required.issubset(reader.fieldnames or []):
                    print("SBIZ local file columns differ; raw lookup skipped.")
                    return {}
                for row in reader:
                    sid = row["상가업소번호"]
                    if sid in ids and pair(row["위도"], row["경도"]):
                        result[sid].append((row, path.name))
            return result
        except UnicodeDecodeError:
            continue
    raise ValueError("Could not decode SBIZ Seoul CSV.")


def coord_candidates(stores, sources, raw):
    missing = {sid for sid, v in stores.items() if not pair(v["latitude"], v["longitude"])}
    sbiz_ids = {s["source_place_id"] for s in sources if s["tea_house_id"] in missing
                and s["provider"] == "sbiz_public_data"}
    raw_rows = sbiz_rows(raw, sbiz_ids)
    candidates = defaultdict(list)

    def add(source, loc, address, origin):
        sid = source["tea_house_id"]
        v = stores[sid]
        if not loc:
            return
        expected, observed = building_key(v["road_address"]), building_key(address)
        address_status = ("same_building" if expected and expected == observed else
                          "different_building" if expected and observed else "unresolved")
        row = dict(tea_house_id=sid, name_ko=v["name_ko"], road_address=v["road_address"],
                   provider=source["provider"], source_place_id=source["source_place_id"],
                   source_record_id=source["source_record_id"], source_address=address,
                   latitude=loc[0], longitude=loc[1], address_status=address_status,
                   origin=origin, review_status="pending")
        if row not in candidates[sid]:
            candidates[sid].append(row)

    for s in sources:
        if s["tea_house_id"] not in missing or s["provider"] not in PUBLIC:
            continue
        add(s, pair(s["source_latitude"], s["source_longitude"]), s["source_address"], "place_sources")
        if s["provider"] == "sbiz_public_data":
            for row, origin in raw_rows.get(s["source_place_id"], []):
                add(s, pair(row["위도"], row["경도"]), row["도로명주소"], origin)

    queue = []
    for sid in sorted(missing):
        v = stores[sid]
        hits = candidates[sid]
        matching = [r for r in hits if r["address_status"] == "same_building"]
        positions = [(r["latitude"], r["longitude"]) for r in matching]
        if any(distance(a, b) > 30 for a in positions for b in positions):
            status = "conflicting_coordinate_candidates"
        elif matching and any(r["address_status"] == "different_building" for r in hits):
            status = "address_conflict_review"
        elif matching:
            status = "public_coordinate_candidate_review"
        elif hits:
            status = "address_review_required"
        else:
            status = "needs_additional_geocoding"
        queue.append(dict(tea_house_id=sid, name_ko=v["name_ko"], road_address=v["road_address"],
                          pilot="yes" if sid in PILOT else "no", candidate_count=len(hits),
                          matching_address_candidates=len(matching), status=status))
    return queue, [r for sid in sorted(candidates) for r in candidates[sid]]


def nearby_context(stores, sources, raw):
    """Reuse completed location searches; each link is origin venue + content ID."""
    cid_owners = defaultdict(set)
    for s in sources:
        if s["provider"] == "tourapi":
            cid_owners[str(s["source_place_id"])].add(s["tea_house_id"])
    latest = {}
    raw_count = 0
    queried = set()
    for path in sorted(raw.glob("tourapi_recommendation_pilot_recovery_*.json")):
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        for store in data["stores"]:
            sid = int(store["store"]["tea_house_id"])
            if sid not in stores:
                continue
            v = stores[sid]
            for event in store.get("recovery_searches", []):
                if event.get("endpoint") != "locationBasedList2" or event.get("complete") is not True:
                    continue
                params = event.get("params", {})
                center = pair(params.get("mapY"), params.get("mapX"))
                venue_loc = pair(v["latitude"], v["longitude"])
                queried.add(sid)
                raw_count += len(event.get("records", []))
                for r in event.get("records", []):
                    cid = str(r.get("contentid") or "")
                    loc = pair(r.get("mapy"), r.get("mapx"))
                    if not cid.isdigit() or not r.get("title"):
                        continue
                    if sid in cid_owners.get(cid, set()):
                        continue  # never link the origin to itself
                    ctype = str(r.get("contenttypeid") or "")
                    meters = distance(venue_loc, loc) if venue_loc and loc else None
                    center_drift = distance(center, venue_loc) if center and venue_loc else None
                    origin_building = building_key(v["road_address"])
                    dest_building = building_key(r.get("addr1"))
                    same_building = bool(origin_building and origin_building == dest_building)
                    if meters is None or center_drift is None or center_drift > 20:
                        status = "coordinate_review"
                    elif same_building:
                        status = "same_building_identity_and_access_review"
                    elif meters > float(params.get("radius", 0)) + 25:
                        status = "radius_discrepancy_review"
                    else:
                        status = "nearby_context_review"
                    row = dict(tea_house_id=sid, name_ko=v["name_ko"], content_id=cid,
                               destination_title=r["title"], destination_address=r.get("addr1"),
                               content_type_id=ctype, candidate_type=CONTEXT_TYPES.get(ctype, "other_review"),
                               latitude=loc[0] if loc else None, longitude=loc[1] if loc else None,
                               straight_line_m=round(meters, 1) if meters is not None else None,
                               origin_center_drift_m=round(center_drift, 1) if center_drift is not None else None,
                               same_building="yes" if same_building else "no",
                               source_file=path.name, collected_at=event.get("collected_at"),
                               source_status="unverified", route_status="not_checked", review_status=status)
                    key = (sid, cid)
                    previous = latest.get(key)
                    if previous is None or (row["collected_at"] or "", path.name) > (
                            previous["collected_at"] or "", previous["source_file"]):
                        latest[key] = row
    rows = sorted(latest.values(), key=lambda r: (r["tea_house_id"],
                  r["straight_line_m"] is None, r["straight_line_m"] or 0, r["content_id"]))
    return queried, raw_count, rows


def run(args):
    if not args.db.is_file():
        raise ValueError(f"DB not found: {args.db}")
    with closing(sqlite3.connect(args.db.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only=ON")
        stores = {r["tea_house_id"]: dict(r) for r in conn.execute("""
            SELECT h.tea_house_id,h.name_ko,h.road_address,h.latitude,h.longitude
            FROM tea_houses h JOIN recommendation_scope_candidates s USING(tea_house_id)
        """)}
        sources = [dict(r) for r in conn.execute("""
            SELECT p.* FROM place_sources p JOIN recommendation_scope_candidates s USING(tea_house_id)
        """)]
    queue, coord = coord_candidates(stores, sources, args.raw)
    queried, raw_count, nearby = nearby_context(stores, sources, args.raw)
    print("=== Public spatial enrichment audit ===")
    print("In-scope stores:", len(stores))
    print("Valid canonical coordinate pairs:", len(stores)-len(queue))
    print("Missing/invalid coordinate pairs:", len(queue))
    print("Coordinate recovery status:", dict(Counter(r["status"] for r in queue)))
    print("Public coordinate observations:", len(coord))
    print("\n=== Pilot missing coordinates ===")
    for r in queue:
        if r["pilot"] == "yes":
            print(r["tea_house_id"], r["name_ko"], "|", r["status"])
    print("\n=== Nearby context from existing TourAPI recovery files ===")
    print("Stores with complete location query:", len(queried))
    print("Raw location response records (may repeat):", raw_count)
    print("Unique origin/content links:", len(nearby))
    print("Unique destination content IDs:", len({r["content_id"] for r in nearby}))
    print("Destination type:", dict(Counter(r["candidate_type"] for r in nearby)))
    print("Candidate review status:", dict(Counter(r["review_status"] for r in nearby)))
    args.out.mkdir(parents=True, exist_ok=True)
    tag = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    reports = [
        ("public_missing_coordinate_review", queue, ("tea_house_id","name_ko","road_address","pilot","candidate_count","matching_address_candidates","status")),
        ("public_coordinate_candidates", coord, ("tea_house_id","name_ko","road_address","provider","source_place_id","source_record_id","source_address","latitude","longitude","address_status","origin","review_status")),
        ("tourapi_nearby_context_candidates", nearby, ("tea_house_id","name_ko","content_id","destination_title","destination_address","content_type_id","candidate_type","latitude","longitude","straight_line_m","origin_center_drift_m","same_building","source_file","collected_at","source_status","route_status","review_status")),
    ]
    for prefix, rows, columns in reports:
        dest = args.out / f"{prefix}_{tag}.csv"
        write(dest, columns, rows)
        print("Report:", dest)
    print("API requests: 0 | Database modifications: None")
    print("No candidate has been verified as a walking route or promoted to canonical data.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DB)
    parser.add_argument("--raw", type=Path, default=RAW)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    try:
        run(args)
    except (ValueError, KeyError, TypeError, OSError, sqlite3.Error) as exc:
        parser.exit(1, f"STOPPED: {type(exc).__name__}: {exc}\n")


if __name__ == "__main__":
    main()
