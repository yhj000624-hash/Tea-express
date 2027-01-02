"""Collect TourAPI pilot observations without writing to SQLite.

Run from repository root after saving in data_pipeline/experiments/.
Uses existing TOUR_API_KEY and the recommendation_v1 snapshot.
Default phase: previously linked content IDs; maximum 50 API attempts.
Raw JSON is staged for review, not approved for canonical integration.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sqlite3
from urllib.parse import unquote
from contextlib import closing

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "database/tea_express_recommendation_v1.db"
RAW = ROOT / "data/raw"
BASE_URL = "https://apis.data.go.kr/B551011/KorService2"

PILOT_IDS = (
    240, 90, 247, 115, 241, 244, 74, 79, 242, 122,
    246, 83, 91, 119, 186, 245, 68, 243, 62,
    50, 151, 55, 61, 18, 63,
)
SEARCH_KEYWORDS = {
    79: "지대방", 91: "오설록", 119: "다인", 186: "동양찻집",
    68: "차마시는뜰", 62: "월하보이", 151: "델픽",
    55: "오설록", 61: "나무새찻집", 18: "라두스티하우스",
    63: "명가원",
}
EXTRA_ALIASES = {91: ("오설록 티하우스 MMCA",),
                55: ("오설록티하우스 용산파크점",),
}


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def normalise_name(value):
    return re.sub(r"[\W_]+", "", value or "").casefold()


def building_key(address):
    match = re.search(
        r"([가-힣]+구)\s+([가-힣0-9·.\-]+(?:로|길))\s+(\d+(?:-\d+)?)",
        address or "",
    )
    return match.groups() if match else None


class StopCollection(RuntimeError):
    pass


class TourAPI:
    def __init__(self, api_key, budget):
        self.api_key = unquote(api_key)
        self.budget = budget
        self.attempts = 0

    def request(self, endpoint, **params):
        if self.attempts >= self.budget:
            raise StopCollection("Request budget reached")
        self.attempts += 1
        query = {
            "serviceKey": self.api_key,
            "MobileOS": "ETC",
            "MobileApp": "TeaExpress",
            "_type": "json",
            **params,
        }
        try:
            response = requests.get(f"{BASE_URL}/{endpoint}", params=query, timeout=15)
        except requests.RequestException as exc:
            # Never include the requested URL or API key in error output.
            raise StopCollection(f"Network error: {type(exc).__name__}") from None
        if response.status_code in (401, 403, 429):
            raise StopCollection(f"HTTP {response.status_code}; check access/quota")
        if response.status_code != 200:
            raise RuntimeError(f"HTTP {response.status_code}")
        try:
            result = response.json()["response"]
            code = str(result["header"]["resultCode"])
            if code != "0000":
                if code in ("22", "30", "31", "32"):
                    raise StopCollection(f"TourAPI stopped on result code: {code}")
                raise RuntimeError(f"TourAPI result code: {code}")
            body = result["body"]
            items = body.get("items") or {}
            records = items.get("item") or [] if isinstance(items, dict) else []
            if isinstance(records, dict):
                records = [records]
            if not isinstance(records, list) or not all(isinstance(x, dict) for x in records):
                raise ValueError("Unexpected item structure")
            total = body.get("totalCount")
            total = int(total) if total is not None and total != "" else None
        except (ValueError, KeyError, TypeError):
            raise RuntimeError("Unexpected TourAPI response format") from None
        return {
            "endpoint": endpoint,
            "params": params,  # no serviceKey
            "collected_at": utc_now(),
            "total_count": total,
            "records": records,
            "complete": total is not None and len(records) >= total,
        }


def attempt(api, entry, name, **params):
    try:
        result = api.request(name, **params)
        entry[name] = result
        return result
    except StopCollection:
        raise
    except RuntimeError as err:
        entry[name] = {"error": str(err), "endpoint": name, "params": params}
        print(f"  {name}: {err}")
        return None


def aliases_for(store, sources):
    values = [store["name_ko"], store["name_en"]]
    values += [s["source_name"] for s in sources]
    values += list(EXTRA_ALIASES.get(store["tea_house_id"], ()))
    return {normalise_name(v) for v in values if v and normalise_name(v)}


def match_identity(item, store, aliases):
    expected = building_key(store["road_address"])
    observed = building_key(item.get("addr1"))
    name_ok = normalise_name(item.get("title")) in aliases
    return {
        "name_matches_alias": name_ok,
        "building_matches": (
            expected == observed if expected is not None and observed is not None else None
        ),
        "title": item.get("title"),
        "address": item.get("addr1"),
    }


def content_type(record):
    value = str(record.get("contenttypeid") or "").strip()
    return value if re.fullmatch(r"\d{2}", value) else None


def collect_details(api, entry, store, aliases, cid, search_record=None, linked=None, multiple=False):
    entry.update({
        "content_id": cid,
        "link_origin": "existing_db_link" if linked is not None else "search_match_candidate",
        "existing_source_record_id": linked["source_record_id"] if linked is not None else None,
        "search_record": search_record,
        "review_status": "pending",  # No automatic canonical update.
    })
    common = attempt(api, entry, "detailCommon2", contentId=cid)
    if common is None or not common["records"]:
        entry["status"] = "common_missing_or_failed"
        return
    exact = [r for r in common["records"] if str(r.get("contentid")) == cid]
    if len(exact) != 1:
        entry["status"] = "common_content_id_unconfirmed"
        return
    record = exact[0]
    entry["identity_check"] = identity = match_identity(record, store, aliases)
    if identity["building_matches"] is False:
        entry["identity_status"] = "building_conflict_review"
    elif multiple:
        entry["identity_status"] = "multi_content_scope_review"
    elif identity["name_matches_alias"] and identity["building_matches"] is True:
        entry["identity_status"] = "name_and_building_candidate_match"
    else:
        entry["identity_status"] = "identity_review_required"

    ctype = content_type(record) or content_type(search_record or {})
    entry["content_type_id"] = ctype
    if not ctype:
        entry["status"] = "content_type_missing"
        return
    # Stage all linked observations even if scope is uncertain, preserving
    # the identity warning for the later manual review.
    intro = attempt(api, entry, "detailIntro2", contentId=cid, contentTypeId=ctype)
    repeated = attempt(api, entry, "detailInfo2", contentId=cid, contentTypeId=ctype,
                       numOfRows=100, pageNo=1)
    entry["status"] = (
        "collected" if intro is not None and intro["records"]
        and repeated is not None and repeated["complete"] else "partial"
    )
    print(f"  {cid} / type {ctype} / {entry['identity_status']}")
    for field in ("opentimefood", "restdatefood", "firstmenu", "treatmenu",
                  "parkingfood", "reservationfood", "usetimeculture", "restdateculture",
                  "usetime", "restdate", "chkbabycarriagefood"):
        for r in (intro or {}).get("records", []):
            if r.get(field):
                print(f"    {field}: {str(r[field])[:180]}")
    if repeated is not None:
        keys = sorted({key for row in repeated["records"] for key, val in row.items()
                       if val not in (None, "", [], {})})
        print(f"    detailInfo2 rows: {len(repeated['records'])}; keys: {', '.join(keys)}")
        if not repeated["complete"]:
            print("    Repeated information may be incomplete; review pagination.")
    # No assumption that detailInfo2 includes menu prices; raw records retained.


def stage_store(conn, api, store, sources, result):
    store_id = store["tea_house_id"]
    linked = [s for s in sources if s["provider"] == "tourapi"]
    # Deduplicate by content ID while retaining all existing linked records in metadata.
    linked_by_id = {str(s["source_place_id"]): s for s in linked}
    aliases = aliases_for(store, sources)
    result["observations"] = observations = []
    result["linked_content_ids"] = list(linked_by_id)
    if linked_by_id:
        for cid, source in linked_by_id.items():
            entry = {"content_id": cid}
            observations.append(entry)
            collect_details(api, entry, store, aliases, cid, linked=source,
                            multiple=len(linked_by_id) > 1)
    else:
        keyword = SEARCH_KEYWORDS.get(store_id, store["name_ko"])
        search = attempt(api, result, "searchKeyword2", keyword=keyword,
                         lDongRegnCd=11, numOfRows=100, pageNo=1)
        if search is None:
            result["status"] = "search_failed"
            return
        matches = {}
        near = []
        for record in search["records"]:
            identity = match_identity(record, store, aliases)
            if identity["name_matches_alias"] or identity["building_matches"] is True:
                near.append({"content_id": record.get("contentid"), **identity})
            if identity["name_matches_alias"] and identity["building_matches"] is True and record.get("contentid"):
                matches[str(record["contentid"])] = record
        result["possible_matches"] = near
        result["exact_match_ids"] = list(matches)
        if not search["complete"] or len(matches) != 1:
            result["status"] = "search_incomplete_or_nonunique"
            print(f"  Search review: {len(matches)} exact candidates")
            return
        cid, record = next(iter(matches.items()))
        linked_elsewhere = conn.execute(
            "SELECT tea_house_id FROM place_sources WHERE provider='tourapi' AND source_place_id=?",
            (cid,),
        ).fetchone()
        if linked_elsewhere and linked_elsewhere[0] != store_id:
            result["status"] = "content_id_linked_to_other_venue"
            return
        entry = {"content_id": cid}
        observations.append(entry)
        collect_details(api, entry, store, aliases, cid, search_record=record)
    result["status"] = "observations_staged"


def save_checkpoint(path, payload):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("linked", "unlinked"), default="linked")
    parser.add_argument("--max-requests", type=int, default=50)
    parser.add_argument("--store-id", type=int, action="append", help="Limit to specific pilot ID(s)")
    args = parser.parse_args()
    if args.max_requests < 1:
        parser.error("--max-requests must be positive")
    if args.store_id and not set(args.store_id).issubset(PILOT_IDS):
        parser.error("--store-id must belong to the pilot candidate list")
    if not DB.is_file():
        raise FileNotFoundError(DB)
    load_dotenv(ROOT.parent / ".env")
    api_key = os.getenv("TOUR_API_KEY")
    if not api_key:
        raise RuntimeError("TOUR_API_KEY not loaded from environment")
    api = TourAPI(api_key, args.max_requests)
    RAW.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output = RAW / f"tourapi_recommendation_pilot_{args.phase}_{stamp}.json"
    payload = {
        "phase": args.phase, "request_budget": args.max_requests, "started_at": utc_now(),
        "database": DB.name, "pilot_ids": list(PILOT_IDS), "stores": [],
    }
    # New, uniquely named file. Preserve partial output even when interrupted.
    with output.open("x", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    stop_reason = None
    with closing(sqlite3.connect(DB.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
        conn.row_factory = sqlite3.Row
        jobs = []
        for store_id in PILOT_IDS:
            if args.store_id and store_id not in args.store_id:
                continue
            store = conn.execute(
                """SELECT tea_house_id, name_ko, name_en, road_address, district, category
                   FROM tea_houses WHERE tea_house_id = ?""", (store_id,),
            ).fetchone()
            if store is None:
                print(f"Missing pilot ID: {store_id}")
                continue
            sources = conn.execute(
                """SELECT source_record_id, provider, source_place_id, source_name, source_address
                   FROM place_sources WHERE tea_house_id = ? ORDER BY source_record_id""",
                (store_id,),
            ).fetchall()
            is_linked = any(s["provider"] == "tourapi" for s in sources)
            if is_linked == (args.phase == "linked"):
                jobs.append((store, sources))
        payload["planned_store_ids"] = [s["tea_house_id"] for s, _ in jobs]
        print(f"Phase: {args.phase}; planned stores: {len(jobs)}; budget: {api.budget}")
        try:
            for store, sources in jobs:
                if api.attempts >= api.budget:
                    raise StopCollection("Request budget reached")
                result = {"store": dict(store), "status": "in_progress"}
                payload["stores"].append(result)
                print(f"\n{store['tea_house_id']} | {store['name_ko']}")
                try:
                    stage_store(conn, api, store, sources, result)
                finally:
                    payload["api_attempts"] = api.attempts
                    save_checkpoint(output, payload)
        except (StopCollection, KeyboardInterrupt) as exc:
            stop_reason = str(exc) if isinstance(exc, StopCollection) else "Interrupted by user"
        finally:
            payload["api_attempts"] = api.attempts
            payload["stop_reason"] = stop_reason
            payload["finished_at"] = utc_now()
            save_checkpoint(output, payload)

    entries = [e for s in payload["stores"] for e in s.get("observations", [])]
    print("\n=== COLLECTION SUMMARY ===")
    print("Planned stores:", len(payload["planned_store_ids"]))
    print("Attempted stores:", len(payload["stores"]))
    print("Content records staged:", len(entries))
    print("Completed detail retrievals:", sum(e.get("status") == "collected" for e in entries))
    print("API attempts:", api.attempts)
    print("Stop reason:", stop_reason or "none")
    print("Database modifications: None")
    print("Output:", output)


if __name__ == "__main__":
    main()
