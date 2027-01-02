"""Audit already downloaded TourAPI JSON. No API calls or DB writes.

Run: python -m data_pipeline.quality.audit_tourapi_raw_coverage
Reports field availability (not factual verification) and previously unmapped
fields. Pilot report tracks endpoint completion and raw identifiers, not quotes.
"""
import argparse
import csv
import json
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from data_pipeline.database.stage_tourapi_recommendation import COMMON, INTRO

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
DB = ROOT / "database/tea_express_recommendation_v1.db"
OUT = ROOT / "data/processed"
PILOT = (240, 90, 247, 115, 241, 244, 74, 79, 242, 122, 246, 83,
         91, 119, 186, 68, 243, 62, 50, 151, 55, 61, 18, 63)
DETAILS = ("detailCommon2", "detailIntro2", "detailInfo2")
ENDPOINTS = DETAILS + ("searchKeyword2", "areaBasedList2", "locationBasedList2",
                       "detailImage2", "detailPetTour2", "searchFestival2")
METADATA = {"contentid", "contenttypeid", "createdtime", "modifiedtime",
            "serialnum", "fldgubun", "cpyrhtDivCd", "cat1", "cat2", "cat3",
            "lclsSystm1", "lclsSystm2", "lclsSystm3", "lDongRegnCd",
            "lDongSignguCd", "areacode", "sigungucode", "mlevel"}
ALREADY_IDENTITY = {"title", "addr1", "addr2", "zipcode", "mapx", "mapy"}
IMAGE = {"firstimage", "firstimage2", "originimgurl", "smallimageurl",
         "imgname"}
# Candidate interpretations only. They are not verified field mappings.
PRIORITY = {
    "overview": "criterion_relevant_text_review",
    "restroom": "visitor_facility_review",
    "chkcreditcardshopping": "payment_review",
    "chkcreditcardfood": "payment_review",
    "fairday": "schedule_scope_review",
    "saleitem": "store_relevance_review",
    "expguide": "experience_program_review",
    "expagerange": "experience_age_review",
    "useseason": "seasonal_availability_review",
    "usefee": "fee_scope_review",
    "usagefee": "fee_scope_review",
    "spendtime": "visit_duration_review",
    "scale": "venue_size_review",
    "seat": "seating_review",
    "smoking": "visitor_facility_review",
    "kidsfacility": "visitor_facility_review",
    "packing": "takeaway_review",
    "reservation": "reservation_scope_review",
    "reservationculture": "reservation_scope_review",
    "infotext": "repeated_fact_review",
    "infoname": "repeated_fact_review",
}


def nonempty(x):
    return x is not None and x != "" and x != [] and x != {} and (
        not isinstance(x, str) or x.strip().lower() not in ("", "null", "none", "unknown", "n/a"))


def classify(endpoint, field):
    if endpoint == "detailCommon2" and field in COMMON:
        return "mapped_for_review", COMMON[field]
    if endpoint == "detailIntro2" and field in INTRO:
        return "mapped_for_review", INTRO[field]
    if field in METADATA:
        return "metadata", ""
    if field in IMAGE:
        return "image_not_priority", ""
    if field in ALREADY_IDENTITY:
        return "identity_metadata", ""
    if field == "overview":
        return "partially_mapped_semantic", PRIORITY[field]
    if field in ("infotext", "infoname"):
        return "partially_mapped_repeated", PRIORITY[field]
    if field in PRIORITY:
        return "additional_review_target", PRIORITY[field]
    if endpoint in DETAILS:
        return "unmapped_detail_review", ""
    return "other_or_unknown_endpoint", ""


def walk_records(node, context="unknown"):
    """Detect explicitly identified raw API records, not arbitrary metadata rows.

    Older files may not expose an endpoint name. Keep such rows as unknown;
    never guess which service produced an observation.
    """
    if isinstance(node, dict):
        declared = node.get("endpoint")
        if isinstance(declared, str) and declared in ENDPOINTS:
            context = declared
        cid = node.get("contentid")
        if cid is not None and str(cid).isdigit() and any(
                k not in METADATA for k in node):
            yield context, str(cid), node
        for key, value in node.items():
            inherited = key if key in ENDPOINTS else context
            yield from walk_records(value, inherited)
    elif isinstance(node, list):
        for value in node:
            yield from walk_records(value, context)


def write_csv(path, rows, columns):
    with path.open("x", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def run(args):
    if not args.db.is_file():
        raise ValueError(f"DB not found: {args.db}")
    paths = sorted(args.raw.glob("tourapi*.json"))
    if not paths:
        raise ValueError(f"No TourAPI JSON files in {args.raw}")
    with closing(sqlite3.connect(args.db.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
        conn.execute("PRAGMA query_only=ON")
        scope = {r[0] for r in conn.execute("SELECT tea_house_id FROM recommendation_scope_candidates")}
        pilot = set(PILOT) & scope
        names = dict(conn.execute("SELECT tea_house_id,name_ko FROM tea_houses"))
        linked = defaultdict(set)
        for sid, cid in conn.execute("SELECT tea_house_id,source_place_id FROM place_sources WHERE provider='tourapi'"):
            if sid in scope:
                linked[str(cid)].add(sid)

    inventory = defaultdict(lambda: {"ids": set(), "files": set(), "seen": 0, "nonempty": 0,
                                     "nonempty_ids": set()})
    file_rows = []
    # Keep every observed content/endpoint and its latest successful response.
    # Older complete data are not discarded simply because a newer attempt failed.
    pilot_observations = {}
    search_outcomes = defaultdict(list)

    for path in paths:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        records = list(walk_records(data))
        file_rows.append({"file": path.name, "records_seen": len(records),
                          "unique_content_ids": len({cid for _, cid, _ in records}),
                          "endpoints": "|".join(sorted({ep for ep, _, _ in records})),
                          "status": "recognized" if records else "no_identified_api_rows"})
        for ep, cid, record in records:
            for field, value in record.items():
                group = inventory[(ep, field)]
                group["seen"] += 1
                group["ids"].add(cid)
                group["files"].add(path.name)
                if nonempty(value):
                    group["nonempty"] += 1
                    group["nonempty_ids"].add(cid)
        if not path.name.startswith("tourapi_recommendation_pilot_"):
            continue
        if not isinstance(data, dict) or not isinstance(data.get("stores"), list):
            raise ValueError(f"Unexpected pilot file schema: {path.name}")
        for store in data["stores"]:
            sid = int(store["store"]["tea_house_id"])
            if sid not in pilot:
                continue
            search = store.get("searchKeyword2")
            if isinstance(search, dict):
                search_outcomes[sid].append((path.name, search.get("total_count"),
                                             store.get("status", "unknown")))
            for entry in store.get("observations", []):
                cid = str(entry.get("content_id") or "")
                if not cid.isdigit():
                    continue
                identity = entry.get("identity_status", "identity_review_required")
                for ep in DETAILS:
                    response = entry.get(ep)
                    if not isinstance(response, dict):
                        continue
                    rows = [r for r in response.get("records", [])
                            if str(r.get("contentid")) == cid]
                    timestamp = str(response.get("collected_at") or "")
                    key = (sid, cid, ep)
                    # Preserve a successful prior response if subsequent request fails.
                    success = "error" not in response and isinstance(response.get("records"), list)
                    if not success:
                        continue
                    candidate = (timestamp, path.name, rows, response.get("complete"),
                                 response.get("total_count"), identity,
                                 str(entry.get("content_type_id") or ""))
                    old = pilot_observations.get(key)
                    if old is None or candidate[:2] > old[:2]:
                        pilot_observations[key] = candidate

    all_fields = []
    for (ep, field), group in sorted(inventory.items()):
        status, purpose = classify(ep, field)
        all_fields.append({"endpoint": ep, "raw_field": field,
                           "records_seen": group["seen"],
                           "nonempty_records": group["nonempty"],
                           "unique_content_ids": len(group["ids"]),
                           "nonempty_content_ids": len(group["nonempty_ids"]),
                           "linked_in_scope_venues": len(set().union(
                               *(linked.get(cid, set()) for cid in group["nonempty_ids"]))),
                           "files": "|".join(sorted(group["files"])),
                           "mapping_status": status, "review_purpose": purpose})

    endpoint_rows, venue_rows = [], []
    for sid in PILOT:
        if sid not in pilot:
            continue
        ids = sorted({cid for s, cid, ep in pilot_observations if s == sid})
        detail_ids = set()
        for cid in ids:
            for ep in DETAILS:
                found = pilot_observations.get((sid, cid, ep))
                if found is None:
                    endpoint_rows.append({"tea_house_id": sid, "name_ko": names.get(sid, ""),
                                          "content_id": cid, "endpoint": ep,
                                          "status": "not_successfully_collected"})
                    continue
                ts, file, rows, complete, total, identity, ctype = found
                fields = sorted({k for r in rows for k, v in r.items() if nonempty(v)})
                if ep == "detailCommon2" and rows:
                    detail_ids.add(cid)
                extra = [k for k in fields if classify(ep, k)[0] in {
                    "additional_review_target", "unmapped_detail_review",
                    "partially_mapped_semantic", "partially_mapped_repeated"}]
                endpoint_rows.append({"tea_house_id": sid, "name_ko": names.get(sid, ""),
                                      "content_id": cid, "content_type_id": ctype,
                                      "endpoint": ep, "status": "complete" if complete is True else "partial_or_unknown",
                                      "rows": len(rows), "total_count": total,
                                      "identity_status": identity,
                                      "nonempty_fields": "|".join(fields),
                                      "review_fields": "|".join(extra),
                                      "file": file, "collected_at": ts})
        outcomes = search_outcomes[sid]
        venue_rows.append({"tea_house_id": sid, "name_ko": names.get(sid, ""),
                           "linked_content_ids": "|".join(sorted(cid for cid in linked if sid in linked[cid])),
                           "raw_common_content_ids": "|".join(sorted(detail_ids)),
                           "raw_detail_status": "common_record_available" if detail_ids else "no_pilot_common_record",
                           "last_keyword_total": outcomes[-1][1] if outcomes else "",
                           "last_keyword_status": outcomes[-1][2] if outcomes else ""})

    args.out.mkdir(parents=True, exist_ok=True)
    tag = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    reports = [
        ("tourapi_raw_file_audit", file_rows, ("file", "records_seen", "unique_content_ids", "endpoints", "status")),
        ("tourapi_raw_field_audit", all_fields, ("endpoint", "raw_field", "records_seen", "nonempty_records",
            "unique_content_ids", "nonempty_content_ids", "linked_in_scope_venues", "files",
            "mapping_status", "review_purpose")),
        ("tourapi_pilot_endpoint_audit", endpoint_rows, ("tea_house_id", "name_ko", "content_id",
            "content_type_id", "endpoint", "status", "rows", "total_count", "identity_status",
            "nonempty_fields", "review_fields", "file", "collected_at")),
        ("tourapi_pilot_venue_audit", venue_rows, ("tea_house_id", "name_ko", "linked_content_ids",
            "raw_common_content_ids", "raw_detail_status", "last_keyword_total", "last_keyword_status")),
    ]
    print("=== TourAPI raw coverage audit ===")
    print("Raw JSON files:", len(paths))
    print("In-scope DB venues:", len(scope))
    print("In-scope venues with linked TourAPI IDs:", len(set().union(*linked.values())))
    print("Pilot venues:", len(pilot))
    print("Pilot common-record coverage:", dict(Counter(r["raw_detail_status"] for r in venue_rows)))
    print("Pilot endpoint status:", dict(Counter(r["status"] for r in endpoint_rows)))
    print("Nonempty field types:", dict(Counter(r["mapping_status"] for r in all_fields if r["nonempty_records"])))
    print("\n=== Additional detail fields (not verified facts) ===")
    for row in sorted(all_fields, key=lambda r: (-r["nonempty_content_ids"], r["endpoint"], r["raw_field"])):
        if row["nonempty_records"] and row["mapping_status"] in {
                "additional_review_target", "unmapped_detail_review",
                "partially_mapped_semantic", "partially_mapped_repeated"}:
            print(f'{row["endpoint"]}.{row["raw_field"]}: '
                  f'{row["nonempty_content_ids"]} content IDs | {row["mapping_status"]}')
    print("\n=== Pilot venues without collected common record ===")
    for row in venue_rows:
        if row["raw_detail_status"] == "no_pilot_common_record":
            print(f'{row["tea_house_id"]} | {row["name_ko"]} | last search total: {row["last_keyword_total"]}')
    for prefix, rows, cols in reports:
        dest = args.out / f"{prefix}_{tag}.csv"
        write_csv(dest, rows, cols)
        print("Report:", dest)
    print("API requests: 0")
    print("Database modifications: None")
    print("Field counts are raw availability, not canonical or verified data coverage.")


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
