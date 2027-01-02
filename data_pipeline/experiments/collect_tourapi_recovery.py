"""One-venue TourAPI recovery: reuse cached raw candidates, then bounded search.

Preview: python -m data_pipeline.experiments.collect_tourapi_recovery --store-id 79
Collect: python -m data_pipeline.experiments.collect_tourapi_recovery --store-id 79 --run

Only TourAPI is called. No Tavily, LLM or SQLite writes.
A name+building match stages observations for human review, never a DB merge.
"""
import argparse
import json
import math
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from .collect_tourapi_recommendation_pilot import (
    TourAPI, StopCollection, aliases_for, match_identity, collect_details,
    save_checkpoint, utc_now,
)
from data_pipeline.quality.audit_tourapi_raw_coverage import walk_records

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "database/tea_express_recommendation_v1.db"
RAW = ROOT / "data/raw"
# Search hints only. These are not verified aliases for entity matching.
HINTS = {
    79: ("지대", "인사동 지대방"),
    91: ("현대미술관", "오설록 티하우스 MMCA"),
    119: ("다인茶人", "다인차인"),
    186: ("동양찻집 수락산", "수락산 찻집"),
    68: ("차 마시는 뜰", "차마시는"),
    62: ("월하", "월하 보이"),
    151: ("델픽 안국", "DELPIC"),
    61: ("나무새", "나무새 찻집"),
    18: ("라두스", "라두스 티하우스"),
    63: ("보이차명가원", "명가원 보이차"),
}


def key(endpoint, params):
    # For keyword searches preserve literal spelling/spacing; casefold only.
    if endpoint == "searchKeyword2":
        return endpoint, str(params.get("keyword", "")).strip().casefold(), int(params.get("pageNo", 1))
    return endpoint, json.dumps(params, sort_keys=True, ensure_ascii=False)


def cache(raw, sid):
    """Reuse records from all raw files; track known same-venue search attempts."""
    records = []
    attempted = set()
    detail_started = set()
    completed = set()
    for path in sorted(raw.glob("tourapi*.json")):
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        for ep, cid, row in walk_records(data):
            if row.get("title") and row.get("addr1"):
                records.append((cid, row, path.name))
        if not isinstance(data, dict) or not isinstance(data.get("stores"), list):
            continue
        for store in data["stores"]:
            if not isinstance(store, dict) or not isinstance(store.get("store"), dict):
                continue
            if str(store["store"].get("tea_house_id")) != str(sid):
                continue
            for ep in ("searchKeyword2", "locationBasedList2"):
                response = store.get(ep)
                if isinstance(response, dict) and isinstance(response.get("params"), dict):
                    attempted.add(key(ep, response["params"]))
            for event in store.get("recovery_searches", []):
                if isinstance(event.get("params"), dict):
                    attempted.add(key(event["endpoint"], event["params"]))
            for entry in store.get("observations", []):
                cid = str(entry.get("content_id") or "")
                if not cid:
                    continue
                if entry.get("detail_started") or any(ep in entry for ep in (
                        "detailCommon2", "detailIntro2", "detailInfo2")):
                    detail_started.add(cid)
                if entry.get("status") == "collected":
                    completed.add(cid)
    return records, attempted, detail_started, completed


def candidates(records, store, aliases):
    """Deduplicate by ID without hiding conflicting identity across records."""
    found = {}
    for cid, record, origin in records:
        check = match_identity(record, store, aliases)
        if not (check["name_matches_alias"] or check["building_matches"] is True):
            continue
        match = check["name_matches_alias"] and check["building_matches"] is True
        item = found.setdefault(cid, {"content_id": cid, "records": [], "exact": []})
        observation = {"title": check["title"], "address": check["address"], "origin": origin,
                       "name_matches_alias": check["name_matches_alias"],
                       "building_matches": check["building_matches"]}
        if observation not in item["records"]:
            item["records"].append(observation)
        if match:
            item["exact"].append(record)
    return found


def select_exact(found, conn, sid):
    exact = [x for x in found.values() if x["exact"] and not any(
        r["building_matches"] is False for r in x["records"])]
    if len(exact) != 1:
        return None
    item = exact[0]
    cid = item["content_id"]
    linked = {r[0] for r in conn.execute(
        "SELECT tea_house_id FROM place_sources WHERE provider='tourapi' AND source_place_id=?", (cid,))}
    if linked - {sid}:
        print("BLOCKED: content ID already linked to another venue:", cid)
        return None
    return cid, item["exact"][-1]


def plan_searches(store, sources, attempted, keywords, radius):
    variants = list(keywords or (store["name_ko"], *HINTS.get(store["tea_house_id"], ()),
                                 *(s["source_name"] for s in sources)))
    jobs, seen = [], set(attempted)
    for word in variants:
        if not isinstance(word, str) or not word.strip():
            continue
        params = {"keyword": word.strip(), "lDongRegnCd": 11, "numOfRows": 100, "pageNo": 1}
        marker = key("searchKeyword2", params)
        if marker not in seen:
            jobs.append(("searchKeyword2", params))
            seen.add(marker)
    lat, lng = store["latitude"], store["longitude"]
    if isinstance(lat, (int, float)) and isinstance(lng, (int, float)) and (
            math.isfinite(lat) and math.isfinite(lng) and 37.3 < lat < 37.8 and 126.7 < lng < 127.3):
        params = {"mapX": round(lng, 7), "mapY": round(lat, 7), "radius": radius,
                  "numOfRows": 100, "pageNo": 1}
        marker = key("locationBasedList2", params)
        if marker not in seen:
            # Search the small radius before speculative alternative names.
            jobs.insert(0, ("locationBasedList2", params))
    else:
        print("Location search unavailable: no valid canonical coordinate pair.")
    return jobs


def print_candidates(found):
    print("=== Candidate review (not confirmed duplicates) ===")
    for cid, item in sorted(found.items(), key=lambda pair: (not bool(pair[1]["exact"]), pair[0])):
        for r in item["records"]:
            print(cid, "|", r["title"], "|", r["address"],
                  "| name:", r["name_matches_alias"], "| building:", r["building_matches"])
    if not found:
        print("No matching name or building candidates.")


def run(args, api_factory=TourAPI):
    if not args.db.is_file():
        raise ValueError(f"Database not found: {args.db}")
    with closing(sqlite3.connect(args.db.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only=ON")
        store = conn.execute("""
            SELECT h.* FROM tea_houses h JOIN recommendation_scope_candidates s
                ON h.tea_house_id=s.tea_house_id WHERE h.tea_house_id=?
        """, (args.store_id,)).fetchone()
        if store is None:
            raise ValueError("ID is not an in-scope recommendation venue.")
        sources = conn.execute("SELECT * FROM place_sources WHERE tea_house_id=?",
                               (args.store_id,)).fetchall()
        aliases = aliases_for(store, sources)
        records, attempted, detail_started, completed = cache(args.raw, args.store_id)
        jobs = plan_searches(store, sources, attempted, args.keyword, args.radius)
        found = candidates(records, store, aliases)
        hit = select_exact(found, conn, args.store_id)
        print(f'{store["tea_house_id"]} | {store["name_ko"]} | {store["road_address"]}')
        print("Previous search attempts:", len(attempted), "| Completed content IDs:", sorted(completed))
        print_candidates(found)
        print("Planned new search requests:", min(len(jobs), args.max_searches))
        for endpoint, params in jobs[:args.max_searches]:
            print(" ", endpoint, params)
        print("Maximum total API attempts:", args.max_requests)
        if not args.run:
            print("PREVIEW: API requests: 0 | Database modifications: None")
            return
        from dotenv import load_dotenv
        load_dotenv(ROOT.parent / ".env")
        api_key = os.getenv("TOUR_API_KEY")
        if not api_key:
            raise ValueError("TOUR_API_KEY is missing from .env")
        api = api_factory(api_key, args.max_requests)
        args.raw.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        path = args.raw / f"tourapi_recommendation_pilot_recovery_{stamp}.json"
        result = {"store": dict(store), "status": "in_progress", "observations": [],
                  "recovery_searches": []}
        payload = {"phase": "recovery", "database": args.db.name, "stores": [result],
                   "request_budget": args.max_requests, "started_at": utc_now()}
        with path.open("x", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        incomplete_search = False
        try:
            if hit is None:
                for endpoint, params in jobs[:args.max_searches]:
                    if api.attempts >= api.budget:
                        break
                    event = {"endpoint": endpoint, "params": params, "status": "attempted"}
                    result["recovery_searches"].append(event)
                    save_checkpoint(path, payload)  # persist before external request
                    response = api.request(endpoint, **params)
                    event.update(response)
                    event["status"] = "completed"
                    save_checkpoint(path, payload)
                    print(endpoint, "| total:", response.get("total_count"),
                          "| complete:", response.get("complete"))
                    if endpoint == "searchKeyword2":
                        result["searchKeyword2"] = response  # compatible with old audit
                    records.extend((str(r.get("contentid")), r, path.name) for r in response["records"]
                                   if str(r.get("contentid", "")).isdigit()
                                   and r.get("title") and r.get("addr1"))
                    found = candidates(records, store, aliases)
                    if not response.get("complete"):
                        incomplete_search = True
                    hit = select_exact(found, conn, args.store_id)
                    if hit and not incomplete_search:
                        break
            print_candidates(found)
            result["possible_matches"] = [
                {"content_id": cid, "records": item["records"]} for cid, item in found.items()]
            if hit and not incomplete_search:
                cid, record = hit
                if cid in detail_started:
                    result["status"] = "existing_detail_attempt_review"
                    print("Detail already attempted; reuse/review old raw JSON before repeating:", cid)
                elif api.budget - api.attempts < 3:
                    result["status"] = "insufficient_detail_budget"
                    print("Candidate found; detail retrieval needs 3 remaining requests.")
                else:
                    entry = {"content_id": cid, "detail_started": True}
                    result["observations"].append(entry)
                    save_checkpoint(path, payload)
                    collect_details(api, entry, store, aliases, cid, search_record=record)
                    result["status"] = "observations_staged"
            else:
                result["status"] = "incomplete_search_review" if incomplete_search else "no_unique_match_review"
                print("No unique complete name+building match. No detail calls; retain unknown.")
        except (StopCollection, RuntimeError, KeyboardInterrupt) as exc:
            result["status"] = "interrupted_or_failed"
            payload["stop_reason"] = type(exc).__name__
            print("Collection stopped:", type(exc).__name__)
        finally:
            payload["api_attempts"] = api.attempts
            payload["finished_at"] = utc_now()
            save_checkpoint(path, payload)
        print("Status:", result["status"])
        print("API attempts:", api.attempts)
        print("Output:", path)
        print("Database modifications: None")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store-id", required=True, type=int)
    parser.add_argument("--keyword", action="append", help="Optional alternative search word; repeatable")
    parser.add_argument("--radius", type=int, default=150)
    parser.add_argument("--max-searches", type=int, default=3)
    parser.add_argument("--max-requests", type=int, default=6)
    parser.add_argument("--db", type=Path, default=DB)
    parser.add_argument("--raw", type=Path, default=RAW)
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    if not (1 <= args.max_searches <= 5 and 1 <= args.max_requests <= 10
            and 50 <= args.radius <= 500):
        parser.error("Use max-searches 1..5, max-requests 1..10, radius 50..500m")
    try:
        run(args)
    except (ValueError, KeyError, TypeError, OSError, sqlite3.Error) as exc:
        parser.exit(1, f"STOPPED: {type(exc).__name__}: {exc}\n")


if __name__ == "__main__":
    main()
