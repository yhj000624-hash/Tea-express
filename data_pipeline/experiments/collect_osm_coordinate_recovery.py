"""One-request OSM coordinate recovery for five unresolved Tea-Express venues.
Preview by default. --run saves a raw response and a review report, never a DB update.
OSM coordinates are candidates, not verified venue locations.
"""
import argparse
import hashlib
import json
import math
import os
import re
import sqlite3
import unicodedata
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "database/tea_express_recommendation_v1.db"
RAW = ROOT / "data/raw"
PROCESSED = ROOT / "data/processed"
URL = "https://overpass-api.de/api/interpreter"
ATTRIBUTION = "© OpenStreetMap contributors"
LICENSE_URL = "https://www.openstreetmap.org/copyright"
BBOX = "(37.4,126.75,37.75,127.25)"
NAME_KEYS = ("name", "name:ko", "name:en", "official_name", "alt_name", "brand")

# Explicit aliases for the reviewed stores; generic brand names are weaker evidence.
TARGETS = {
    138: (["가화당", "Gahwadang", "Gahwa Dang"], [], []),
    153: (["사랑 경복궁", "사랑_경복궁", "경복궁 사랑"], ["사랑"], ["경복궁 복합편의시설", "국립민속박물관"]),
    218: (["차실"], [], ["서울가족플라자"]),
    229: (["국회 의원회관 다사랑", "의원회관 다사랑"], ["다사랑"], ["국회 의원회관", "의원회관", "국회사무처"]),
    234: (["오가다 목동점", "카페 오가다 목동점", "카페(cafe)오가다(목동점)"], ["오가다", "카페 오가다", "Ogada"], ["목동파라곤"]),
}


def utc():
    return datetime.now(timezone.utc).isoformat()


def norm(s):
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", s or "")).casefold()


def building(s):
    m = re.search(r"([가-힣]+구)\s+([가-힣0-9·.\-]+(?:로|길))\s*(\d+(?:-\d+)?)", s or "")
    return m.groups() if m else None


def pair(lat, lon):
    try:
        lat, lon = float(lat), float(lon)
        if math.isfinite(lat) and math.isfinite(lon) and 37.4 <= lat <= 37.75 and 126.75 <= lon <= 127.25:
            return (lat, lon)
    except (TypeError, ValueError, OverflowError):
        pass
    return None


def pair_seq(x):
    return pair(*x) if isinstance(x, (list, tuple)) and len(x) == 2 else None


def distance(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = math.sin((lat2-lat1)/2)**2 + math.cos(lat1)*math.cos(lat2)*math.sin((lon2-lon1)/2)**2
    return 2*6371000*math.asin(math.sqrt(max(0, min(1, h))))


def read_report(path, db):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if Path(data["db"]).resolve() != db.resolve():
        raise ValueError(f"Report belongs to another database: {path}")
    rows = {r["tea_house_id"]: r for r in data["rows"]}
    if len(rows) != len(data["rows"]):
        raise ValueError(f"Duplicate venue rows: {path}")
    return data, rows


def load_targets(db, license_path, elevator_path):
    if not db.is_file():
        raise FileNotFoundError(db)
    _, license_rows = read_report(license_path, db)
    elevator, elevator_rows = read_report(elevator_path, db)
    if elevator["license_review_sha256"] != hashlib.sha256(license_path.read_bytes()).hexdigest():
        raise ValueError("Elevator and license review reports do not match")
    targets = []
    with closing(sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)) as c:
        c.row_factory = sqlite3.Row
        venues = c.execute("""SELECT h.* FROM tea_houses h
            JOIN recommendation_scope_candidates s USING(tea_house_id)
            ORDER BY h.tea_house_id""").fetchall()
        if len(venues) != len({v["tea_house_id"] for v in venues}):
            raise ValueError("Duplicate scope rows")
        for v in venues:
            sid = v["tea_house_id"]
            if sid not in TARGETS or pair(v["latitude"], v["longitude"]):
                continue
            l, e = license_rows[sid], elevator_rows[sid]
            if (l["name"], l["canonical_address"], l["canonical_jibun"]) != (v["name_ko"], v["road_address"], v["jibun_address"]):
                raise ValueError(f"License review identity changed: {sid}")
            if (e["name"], e["address"], e["jibun"]) != (v["name_ko"], v["road_address"], v["jibun_address"]):
                raise ValueError(f"Elevator review identity changed: {sid}")
            names, weak, hosts = TARGETS[sid]
            refs = {k: p for k, p in {
                "license_original": pair_seq(l.get("original_wgs84")),
                "license_additional": pair_seq(l.get("additional_wgs84")),
                "elevator_building": pair_seq(e.get("candidate")),
            }.items() if p}
            targets.append(dict(tea_house_id=sid, name=v["name_ko"], road_address=v["road_address"],
                jibun_address=v["jibun_address"], exact_names=sorted(set([v["name_ko"], *names])),
                weak_names=weak, host_names=hosts, reference_coordinates=refs))
    return targets


def qstr(s):
    return json.dumps(s, ensure_ascii=False)


def name_pattern(names):
    # Flexible punctuation/spacing without matching additional words or arbitrary branches.
    sep = "[[:space:][:punct:]]*"
    return "^(" + "|".join(sep.join(re.escape(ch) for ch in norm(n)) for n in names if norm(n)) + ")$"


def make_query(targets):
    statements = set()
    for t in targets:
        names = t["exact_names"] + t["weak_names"] + t["host_names"]
        pattern = name_pattern(names)
        for key in NAME_KEYS:
            statements.add(f'nwr[{qstr(key)}~{qstr(pattern)},i]{BBOX};')
        b = building(t["road_address"])
        if b:
            _, street, number = b
            statements.add(f'nwr["addr:street"={qstr(street)}]["addr:housenumber"={qstr(number)}]{BBOX};')
    return "[out:json][timeout:60];\n(\n  " + "\n  ".join(sorted(statements)) + "\n);\nout center;\n"


def address_match(t, tags):
    b = building(t["road_address"])
    full = tags.get("addr:full", "")
    full_b = building(full)
    if b and full_b:
        return "building_address_match" if b == full_b else "address_conflict"
    if b and tags.get("addr:street") and tags.get("addr:housenumber"):
        _, street, number = b
        if norm(street) != norm(tags["addr:street"]) or number.strip() != tags["addr:housenumber"].strip():
            return "address_conflict"
        district = tags.get("addr:district") or tags.get("addr:borough")
        if district and district.endswith("구"):
            return "building_address_match" if norm(district) == norm(b[0]) else "address_conflict"
        return "street_number_match_district_unconfirmed"
    if full and t["jibun_address"] and norm(full) == norm(t["jibun_address"]):
        return "jibun_address_match"
    return "address_unconfirmed"


def review(targets, elements):
    result = []
    for t in targets:
        exact, weak, host = ({norm(n) for n in t[k]} for k in ("exact_names", "weak_names", "host_names"))
        candidates = []
        for obj in elements:
            tags = obj.get("tags", {})
            names = {norm(n) for k in NAME_KEYS if k != "brand" for n in tags.get(k, "").split(";")} - {""}
            # Brand alone must never establish venue identity.
            brand = norm(tags.get("brand", ""))
            name_match = names & exact
            weak_match = bool(names & weak or brand in weak or brand in exact)
            host_match = bool(names & host)
            addr = address_match(t, tags)
            same_address = addr in {"building_address_match", "street_number_match_district_unconfirmed", "jibun_address_match"}
            if not (name_match or weak_match or host_match or same_address):
                continue
            point = obj if obj.get("type") == "node" else obj.get("center", {})
            p = pair(point.get("lat"), point.get("lon"))
            refs = {k: round(distance(p, v), 2) for k, v in t["reference_coordinates"].items()} if p else {}
            near = bool(refs and min(refs.values()) <= 100)
            if not (name_match or host_match or same_address or (weak_match and near)):
                continue
            if addr == "address_conflict":
                status = "address_conflict_review"
            elif name_match and same_address:
                status = "name_and_address_candidate_review"
            elif name_match and near:
                status = "name_and_proximity_candidate_review"
            elif (host_match or same_address) and near:
                status = "building_or_other_occupant_review"
            elif weak_match and (near or same_address):
                status = "brand_or_generic_name_review"
            elif name_match or host_match or same_address:
                status = "unconfirmed_identity_review"
            else:
                continue
            if not p:
                status = "no_valid_coordinate_review"
            candidates.append(dict(osm_type=obj.get("type"), osm_id=obj.get("id"), name=tags.get("name"),
                source_url=f'https://www.openstreetmap.org/{obj["type"]}/{obj["id"]}',
                coordinates=p, coordinate_precision="mapped_node" if obj.get("type") == "node" else "geometry_center_proxy",
                name_match=sorted(name_match), weak_name_match=weak_match, host_name_match=host_match,
                address_status=addr, distances_m=refs, verdict=status, tags=tags))
        candidates.sort(key=lambda c: (not bool(c["name_match"]), min(c["distances_m"].values(), default=float("inf"))))
        result.append(dict(**t, candidates=candidates, verdict="candidates_require_review" if candidates else "no_candidate_found"))
    return result


def write_json(path, data):
    with path.open("x", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DB)
    parser.add_argument("--license-review", type=Path, required=True)
    parser.add_argument("--elevator-review", type=Path, required=True)
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    targets = load_targets(args.db, args.license_review, args.elevator_review)
    print("=== OSM missing coordinate recovery ===")
    for t in targets:
        print(t["tea_house_id"], t["name"], "|", t["road_address"] or t["jibun_address"])
        print("  References:", t["reference_coordinates"])
    print("Target stores:", len(targets))
    if not targets:
        print("No unresolved target stores; API requests: 0")
        return
    query = make_query(targets)
    # A stable single-attempt ledger, even if a response was not received.
    query_id = hashlib.sha256(query.encode("utf-8")).hexdigest()[:16]
    attempt = RAW / f"osm_coordinate_recovery_{query_id}_attempt.json"
    print("Query ID:", query_id)
    print("Previous attempt:", attempt.exists())
    print("Planned maximum requests:", 0 if attempt.exists() else 1)
    if not args.run:
        print("PREVIEW: API requests: 0 | Database modifications: None")
        return
    if attempt.exists():
        raise SystemExit("Previous attempt exists; inspect saved files before considering a retry.")
    import requests
    RAW.mkdir(parents=True, exist_ok=True)
    PROCESSED.mkdir(parents=True, exist_ok=True)
    header = dict(db=str(args.db.resolve()), query=query, endpoint=URL, attribution=ATTRIBUTION,
                  license_url=LICENSE_URL, attempted_at=utc(), target_ids=[t["tea_house_id"] for t in targets])
    write_json(attempt, header)
    output = RAW / f"osm_coordinate_recovery_{query_id}_response.json"
    try:
        r = requests.post(URL, data={"data": query}, timeout=(15, 90),
                          headers={"User-Agent": "Tea-Express/1.0 (academic data enrichment)", "Accept": "application/json"},
                          allow_redirects=False)
        payload = None
        try:
            payload = r.json()
        except ValueError:
            pass
        write_json(output, dict(**header, received_at=utc(), http_status=r.status_code,
                                payload=payload, response_text=r.text if payload is None else None))
    except requests.RequestException as exc:
        print("Collection stopped:", type(exc).__name__)
        print("Attempt retained; API attempts: 1 | Database modifications: None")
        raise SystemExit(1) from None
    if r.status_code != 200 or not isinstance(payload, dict) or payload.get("remark") or not isinstance(payload.get("elements"), list):
        print("Collection stopped: response rejected or incomplete. Raw response:", output)
        raise SystemExit(1)
    rows = review(targets, payload["elements"])
    report = PROCESSED / f"osm_coordinate_recovery_{query_id}_review.json"
    write_json(report, dict(**header, reviewed_at=utc(), raw_response=str(output), rows=rows))
    print("OSM elements retrieved:", len(payload["elements"]))
    for row in rows:
        print("\n", row["tea_house_id"], row["name"], "|", row["verdict"])
        for c in row["candidates"]:
            print(" ", c["osm_type"], c["osm_id"], c["name"], c["coordinates"], c["verdict"])
            print("   distances:", c["distances_m"], "|", c["source_url"])
    print("Raw:", output)
    print("Review:", report)
    print("API attempts: 1 | Database modifications: None")
    print("All matches are candidates. ODbL attribution and reuse obligations require review before integration.")


if __name__ == "__main__":
    main()
