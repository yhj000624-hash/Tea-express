"""Read-only entity-resolution audit of distinct canonical tea_house_id pairs.

No database writes, external calls, or merges. Existing deduplicator is not
modified. Output CSV contains candidate decisions and their evidence; thresholds
are initial heuristics, not validated ground truth.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import closing
import csv
from datetime import datetime, timezone
from difflib import SequenceMatcher
from itertools import combinations
import json
from math import asin, cos, isfinite, radians, sin, sqrt
from pathlib import Path
import re
import sqlite3
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "database/tea_express_recommendation_v1.db"
OUT = ROOT / "data/processed"

WEIGHTS = {"name": .35, "address": .30, "phone": .20, "coordinates": .15}
AUTO_SCORE = .90
MANUAL_SCORE = .70
MIN_COVERAGE = .70
MIN_NAME = .80
NEAR_M = 30
MAX_M = 100

# Preserve building main/sub numbers and use district + road + number.
# Scope: Seoul road-name addresses; unparseable addresses are unknown.
ROAD = re.compile(
    r"(?P<district>[가-힣]+구)\s+"
    r"(?P<road>[가-힣A-Za-z0-9·.\-]+(?:대로|로|길))\s*"
    r"(?P<number>\d+(?:\s*-\s*\d+)?)"
)
FLOORS = re.compile(r"(지하|지상)?\s*(\d+)\s*층")
ROOMS = re.compile(r"(?<!\d)(\d{2,5})\s*호(?![가-힣])")

try:
    from data_pipeline.preprocessing.deduplicator import compare_records as legacy_compare
except ImportError:
    legacy_compare = None


def normalize_name(value):
    if not value:
        return ""
    return "".join(ch for ch in unicodedata.normalize("NFKC", str(value)).upper()
                   if ch.isalnum())


def name_similarity(a, b):
    if not a or not b:
        return None
    # Symmetric average: SequenceMatcher can depend on argument order.
    return (SequenceMatcher(None, a, b, autojunk=False).ratio()
            + SequenceMatcher(None, b, a, autojunk=False).ratio()) / 2


def normalize_phone(value):
    if not value:
        return ""
    text = unicodedata.normalize("NFKC", str(value)).strip()
    # Do not silently conflate several numbers, extensions, or arbitrary text.
    if not re.fullmatch(r"[+0-9() .\-]+", text):
        return ""
    digits = re.sub(r"\D", "", text)
    if digits.startswith("0082"):
        digits = "0" + digits[4:].lstrip("0")
    elif digits.startswith("82"):
        digits = "0" + digits[2:].lstrip("0")
    if len(digits) == 8 and digits.startswith(("15", "16", "18")):
        return digits
    return digits if 9 <= len(digits) <= 11 and digits.startswith("0") else ""


def address_key(value, district=None):
    if not value:
        return None
    text = unicodedata.normalize("NFKC", str(value))
    match = ROAD.search(text)
    if not match:
        # District column can be used if the address excludes it.
        if not district or not re.fullmatch(r"[가-힣]+구", str(district)):
            return None
        match = ROAD.search(f"{district} {text}")
    if not match:
        return None
    parts = match.groupdict()
    if district and str(district).strip() != parts["district"]:
        return None
    number = re.sub(r"\s+", "", parts["number"])
    return (parts["district"], parts["road"], number)


def address_detail(value):
    text = unicodedata.normalize("NFKC", str(value or ""))
    floors = {(-int(n) if prefix == "지하" else int(n))
              for prefix, n in FLOORS.findall(text)}
    # Handle explicit multi-floor notation, e.g. 1,3층. Ambiguous range
    # notation is not treated as an exclusive floor mismatch.
    for m in re.finditer(r"((?:\d+\s*,\s*)+\d+)\s*층", text):
        floors.update(int(n) for n in re.findall(r"\d+", m.group(1)))
    if re.search(r"\d+\s*[~～-]\s*\d+\s*층", text):
        floors.clear()
    rooms = {int(n) for n in ROOMS.findall(text)}
    return floors, rooms


def coordinates(row):
    lat, lon = row.get("latitude"), row.get("longitude")
    try:
        lat, lon = float(lat), float(lon)
    except (TypeError, ValueError, OverflowError):
        return None
    if not (isfinite(lat) and isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    return lat, lon


def distance_m(a, b):
    if a is None or b is None:
        return None
    lat1, lon1, lat2, lon2 = map(radians, (*a, *b))
    h = sin((lat2-lat1)/2)**2 + cos(lat1)*cos(lat2)*sin((lon2-lon1)/2)**2
    return 2 * 6371000 * asin(sqrt(max(0., min(1., h))))


def coord_similarity(distance):
    if distance is None:
        return None
    if distance <= NEAR_M:
        return 1.
    if distance <= MAX_M:
        return .5
    return 0.


def known_category(value):
    return str(value).strip().lower() if value and str(value).strip().lower() != "unknown" else ""


def prepare(row, sources):
    row = dict(row)
    row["normalized_name"] = normalize_name(row.get("name_ko") or row.get("name_en"))
    row["normalized_phone"] = normalize_phone(row.get("phone"))
    row["building"] = address_key(row.get("road_address"), row.get("district"))
    row["floors"], row["rooms"] = address_detail(row.get("road_address"))
    row["coordinates"] = coordinates(row)
    row["source_categories"] = sources
    return row


def legacy_result(a, b):
    if legacy_compare is None:
        return {}
    def old_input(x):
        coord = x["coordinates"]
        return {"source_name": x.get("name_ko") or x.get("name_en"),
                "source_address": x.get("road_address") or x.get("jibun_address"),
                "source_phone": x.get("phone"),
                "source_latitude": coord[0] if coord else None,
                "source_longitude": coord[1] if coord else None}
    result = legacy_compare(old_input(a), old_input(b))
    return {"legacy_score": result["score"], "legacy_coverage": result["coverage"],
            "legacy_is_match": result["is_match"],
            "legacy_conflicts": "|".join(result["conflicts"])}


def compare(a, b):
    an, bn = a["normalized_name"], b["normalized_name"]
    ns = name_similarity(an, bn)
    ak, bk = a["building"], b["building"]
    same_building = bool(ak and bk and ak == bk)
    same_road = bool(ak and bk and ak[:2] == bk[:2])
    same_phone = bool(a["normalized_phone"] and b["normalized_phone"]
                      and a["normalized_phone"] == b["normalized_phone"])
    distance = distance_m(a["coordinates"], b["coordinates"])
    triggers = []
    if same_building:
        triggers.append("SAME_BUILDING")
    if same_phone:
        triggers.append("SAME_PHONE")
    if distance is not None and distance <= MAX_M:
        triggers.append("NEAR_COORDINATES")
    if ns is not None and ns >= MIN_NAME:
        triggers.append("SIMILAR_NAME")
    if same_road and ns is not None and ns >= .65:
        triggers.append("SAME_ROAD_NAME_HINT")
    if not triggers:
        return None

    similarities = {
        "name": ns,
        "address": float(same_building) if ak and bk else None,
        "phone": float(same_phone) if a["normalized_phone"] and b["normalized_phone"] else None,
        "coordinates": coord_similarity(distance),
    }
    available = {k: v for k, v in similarities.items() if v is not None}
    coverage = sum(WEIGHTS[k] for k in available)
    score = sum(WEIGHTS[k] * v for k, v in available.items()) / coverage if coverage else None

    exceptions = []
    if ak and bk and not same_building:
        exceptions.append("ADDRESS_CONFLICT")
    if similarities["phone"] == 0:
        exceptions.append("PHONE_CONFLICT")
    if distance is not None and distance > MAX_M:
        exceptions.append("DISTANCE_CONFLICT")
    if same_building and a["floors"] and b["floors"] and a["floors"].isdisjoint(b["floors"]):
        exceptions.append("FLOOR_REVIEW")
    if same_building and a["rooms"] and b["rooms"] and a["rooms"].isdisjoint(b["rooms"]):
        exceptions.append("UNIT_REVIEW")
    ac, bc = known_category(a.get("category")), known_category(b.get("category"))
    if ac and bc and ac != bc:
        exceptions.append("CATEGORY_REVIEW")
    # Provider-specific category labels are only compared within the SAME provider.
    for provider in a["source_categories"].keys() & b["source_categories"].keys():
        if a["source_categories"][provider].isdisjoint(b["source_categories"][provider]):
            exceptions.append("SOURCE_CATEGORY_REVIEW:" + provider)
    # Conservative heuristic only: different branch-like names need manual review.
    # Preserve branch suffixes; do not strip them from the name.
    if an != bn and an.endswith("점") and bn.endswith("점"):
        exceptions.append("BRANCH_NAME_REVIEW")

    # Policy requires two location/contact signals, not merely one.
    near = distance is not None and distance <= NEAR_M
    independent = (same_building and same_phone) or ((same_building or same_phone) and near)
    if exceptions:
        decision = "manual_review"
    elif score is not None and score >= AUTO_SCORE and coverage + 1e-9 >= MIN_COVERAGE and ns is not None and ns >= MIN_NAME and independent:
        decision = "auto_merge_candidate"
    elif coverage + 1e-9 < MIN_COVERAGE or score is None or score >= MANUAL_SCORE:
        decision = "manual_review"
        if coverage + 1e-9 < MIN_COVERAGE:
            exceptions.append("INSUFFICIENT_EVIDENCE")
        if not independent:
            exceptions.append("ADDITIONAL_EVIDENCE_REQUIRED")
    else:
        decision = "separate_candidate"

    return {
        "tea_house_id_a": a["tea_house_id"], "tea_house_id_b": b["tea_house_id"],
        "name_a": a.get("name_ko") or a.get("name_en"),
        "name_b": b.get("name_ko") or b.get("name_en"),
        "normalized_name_a": an, "normalized_name_b": bn,
        "road_address_a": a.get("road_address"), "road_address_b": b.get("road_address"),
        "building_key_a": " ".join(ak) if ak else "",
        "building_key_b": " ".join(bk) if bk else "",
        "phone_a": a.get("phone"), "phone_b": b.get("phone"),
        "normalized_phone_a": a["normalized_phone"], "normalized_phone_b": b["normalized_phone"],
        "category_a": a.get("category"), "category_b": b.get("category"),
        "source_categories_a": json.dumps({k: sorted(v) for k,v in a["source_categories"].items()}, ensure_ascii=False),
        "source_categories_b": json.dumps({k: sorted(v) for k,v in b["source_categories"].items()}, ensure_ascii=False),
        "name_similarity": round(ns, 4) if ns is not None else None,
        "address_similarity": similarities["address"],
        "phone_similarity": similarities["phone"],
        "coordinate_similarity": similarities["coordinates"],
        "distance_m": round(distance, 2) if distance is not None else None,
        "score": round(score, 4) if score is not None else None,
        "coverage": round(coverage, 4),
        "triggers": "|".join(triggers),
        "exception_codes": "|".join(sorted(set(exceptions))),
        "decision": decision,
        "legacy_score": None, "legacy_coverage": None, "legacy_is_match": None, "legacy_conflicts": "",
        **legacy_result(a, b),
        "manual_label": "", "manual_note": "",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DB)
    parser.add_argument("--output-dir", type=Path, default=OUT)
    args = parser.parse_args()
    if not args.db.is_file():
        raise FileNotFoundError(args.db)
    source_categories = defaultdict(lambda: defaultdict(set))
    with closing(sqlite3.connect(args.db.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
        conn.row_factory = sqlite3.Row
        for r in conn.execute("SELECT tea_house_id,provider,source_category FROM place_sources"):
            category = known_category(r["source_category"])
            if category:
                source_categories[r["tea_house_id"]][r["provider"]].add(category)
        venues = [prepare(r, dict(source_categories[r["tea_house_id"]])) for r in conn.execute(
            """SELECT tea_house_id,name_ko,name_en,road_address,jibun_address,
                      district,latitude,longitude,phone,category
               FROM tea_houses ORDER BY tea_house_id""")]
    rows = []
    compared = 0
    for a, b in combinations(venues, 2):
        compared += 1
        result = compare(a, b)
        if result is not None:
            rows.append(result)
    order = {"auto_merge_candidate": 0, "manual_review": 1, "separate_candidate": 2}
    rows.sort(key=lambda r: (order[r["decision"]], -(r["score"] or 0),
                             -(r["name_similarity"] or 0), r["tea_house_id_a"], r["tea_house_id_b"]))
    counts = Counter(r["decision"] for r in rows)
    exceptions = Counter(code for r in rows for code in r["exception_codes"].split("|") if code)
    print("=== Canonical duplicate audit (read-only) ===")
    print("Canonical venues:", len(venues))
    print("All pairs compared:", compared)
    print("Pairs meeting candidate triggers:", len(rows))
    print("Pairs not meeting candidate triggers:", compared-len(rows))
    print("Parsed building keys:", sum(bool(v["building"]) for v in venues))
    print("Valid coordinate pairs:", sum(v["coordinates"] is not None for v in venues))
    print("=== Decisions ===")
    for decision in order:
        print(f"{decision}: {counts[decision]}")
    if legacy_compare is not None:
        print("Legacy auto_matches among triggered pairs:", sum(r["legacy_is_match"] is True for r in rows))
        print("Legacy matches held by new rules:", sum(r["legacy_is_match"] is True and r["decision"] != "auto_merge_candidate" for r in rows))
    else:
        print("Legacy comparison unavailable")
    print("=== Exception codes (not mutually exclusive) ===")
    for code, n in exceptions.most_common():
        print(f"{code}: {n}")
    print("=== Top review pairs (not confirmed duplicates) ===")
    for r in [r for r in rows if r["decision"] != "separate_candidate"][:20]:
        print(f'{r["tea_house_id_a"]} {r["name_a"]} | {r["tea_house_id_b"]} {r["name_b"]} | '
              f'{r["decision"]} | score={r["score"]} coverage={r["coverage"]} m={r["distance_m"]} | {r["exception_codes"]}')
    args.output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output = args.output_dir / f"canonical_duplicate_audit_{stamp}.csv"
    # Always produce a CSV, even if no pairs were triggered.
    fields = list(rows[0]) if rows else ["tea_house_id_a","tea_house_id_b","decision","manual_label","manual_note"]
    with output.open("x", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    print("Database modifications: None")
    print("Output:", output)


if __name__ == "__main__":
    main()
