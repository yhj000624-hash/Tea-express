"""Offline Phase 3 review and one-store-per-query planning; no APIs or DB writes."""
import argparse
import csv
import hashlib
import json
import re
import sys
from collections import Counter
from contextlib import closing
from pathlib import Path
from urllib.parse import urlsplit

DATA = Path("data_pipeline/data/processed")
DB = Path("data_pipeline/database/tea_express_recommendation_v1.db")
CORE = {"menu", "menu_item_price", "opening_hours", "closed_days",
        "reservation_available", "parking_available", "english_menu",
        "english_learning_support", "english_experience_support",
        "business_status", "experience_program"}

def norm(s):
    return re.sub(r"\s+", "", s or "").casefold()

def read_csv(path, encoding="utf-8-sig"):
    with path.open(encoding=encoding, newline="") as f:
        return list(csv.DictReader(f))

def write_csv(path, rows):
    if not rows:
        raise ValueError("No rows to export")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def source_kind(url):
    host = (urlsplit(url or "").hostname or "").lower()
    if host == "data.go.kr" or host.endswith(".data.go.kr"):
        return "raw_snapshot_required"
    if any(host == x or host.endswith("." + x) for x in ("visitseoul.net", "seouldanurim.net")):
        return "public_site_review"
    return "third_party_rights_and_identity_review"

def review_row(sid, name, field, kind, ref, url, status, note, collected="", value=""):
    return dict(tea_house_id=sid, name_ko=name, field=field, source_kind=kind,
                source_ref=ref, source_url=url, review_status=status,
                review_note=note, collected_at=collected or "", public_raw_value=value)

def local_review(repo, db, rows, refs, ids):
    candidates = []
    actions = {(r["tea_house_id"],r["field"]):r["action"] for r in rows}
    direct = [r for r in refs if r["group"] in {"menu","visit","english"}
              and r["action"] == "review_existing_first" and
              r["field"] == r["observed_field"]]
    groups = {}
    for r in direct:
        groups.setdefault((r["tea_house_id"],r["field"]),set()).add(str(r["value"]).strip())
    for r in direct:
        kind = source_kind(r["source_url"])
        note = "Existing reference only; inspect stored source and rights, not a verified fact."
        if len(groups[(r["tea_house_id"],r["field"])]) > 1:
            note += " Different stored values; possible conflict or scope difference."
        if r["tea_house_id"] == 115 and r["field"] == "reservation_available":
            note += " Tea-class reservation does not establish general venue booking."
        if r["tea_house_id"] == 18 and r["field"] == "opening_hours":
            note += " Class announcement may not establish regular opening hours."
        candidates.append(review_row(r["tea_house_id"],r["name_ko"],r["field"],kind,
            f'{r["source_kind"]}:{r["source_id"]}',r["source_url"],"pending_source_review",
            note,r["collected_at"]))
    placeholders = ",".join("?" for _ in ids)
    links = {str(r["source_place_id"]):dict(r) for r in db.execute(
        f"""SELECT p.*,h.name_ko FROM place_sources p JOIN tea_houses h USING(tea_house_id)
            WHERE p.provider='visitseoul' AND p.tea_house_id IN ({placeholders})""",ids)}
    matched = 0
    for filename in ("visitseoul_food.csv","visitseoul_attractions.csv"):
        for r in read_csv(repo/"data_pipeline/data/raw"/filename, encoding="cp949"):
            link = links.get(r["고유번호"])
            if not link or r.get("언어") != "ko":
                continue
            if norm(r["상호명"]) != norm(link["source_name"]):
                raise ValueError(f"Visit Seoul source ID/name mismatch: {r['고유번호']}")
            # Name equality alone is not proof of identity; use existing link + raw address.
            if norm(r["신주소"]) != norm(link["source_address"]):
                status = "raw_address_review"
            elif norm(link["name_ko"]) == norm(r["상호명"]):
                status = "linked_name_match_review"
            elif norm(link["name_ko"]) in norm(r["상호명"]):
                status = "alias_identity_review"
            else:
                status = "identity_mismatch_hold"
            matched += 1
            for col, field in (("운영시간","opening_hours"),("휴무일","closed_days"),
                               ("대표메뉴","menu"),("홈페이지 언어","homepage_languages")):
                val = (r.get(col) or "").strip()
                if not val:
                    continue
                note = "Raw linked Visit Seoul record; check identity, currentness, reuse conditions."
                note += " Current plan: " + actions.get((link["tea_house_id"],field),"not_in_old_plan")
                if field == "homepage_languages":
                    note += " Website languages are NOT evidence of English menu or spoken support."
                if field == "menu":
                    note += " Check that the value is actually a menu; do not extract narrative as food."
                candidates.append(review_row(link["tea_house_id"],link["name_ko"],field,
                    "visitseoul_local_raw",f"{filename}:{r['고유번호']}",r["콘텐츠URL"],status,
                    note,link["last_collected_at"],val))
    print("Existing direct references:",len(direct),
          "| Distinct store-fields:",len(groups))
    print("Linked local Visit Seoul records:",matched)
    print("Review rows:",len(candidates),dict(Counter(r["review_status"] for r in candidates)))
    print("Source groups:",dict(Counter(r["source_kind"] for r in candidates)))
    return candidates

def plan(db, rows, ids, review):
    result = []
    for sid in ids:
        store = dict(db.execute("""SELECT h.name_ko,h.road_address,h.website_url,
            d.english_speaking_staff FROM tea_houses h LEFT JOIN tea_house_details d
            USING(tea_house_id) WHERE h.tea_house_id=?""",(sid,)).fetchone())
        existing = [r for r in rows if r["tea_house_id"] == sid and r["field"] in CORE]
        to_search = {r["field"] for r in existing if r["action"]=="search_needed"}
        to_review = {r["field"] for r in existing if r["action"]=="review_existing_first"}
        present = {r["field"] for r in existing if r["action"]=="present_check_freshness"}
        local = [r for r in review if int(r["tea_house_id"]) == sid and
                 r["source_kind"]=="visitseoul_local_raw" and
                 r["review_status"]=="linked_name_match_review" and r["field"] in CORE]
        # Hold local candidates for review rather than assuming they fill the field.
        local_fields = {r["field"] for r in local}
        to_review |= local_fields & to_search
        to_search -= local_fields
        if store["english_speaking_staff"] in (None,"","unknown"):
            to_search.add("english_speaking_staff")
        attrs = {r[0] for r in db.execute(
            "SELECT attribute_name FROM tea_house_attributes WHERE tea_house_id=? "
            "AND attribute_value_json IS NOT NULL",(sid,))}
        if "tea_features" not in attrs:
            to_search.add("tea_features")
        if not ({"venue_features","atmosphere"} & attrs):
            to_search.add("venue_features")
        programs = db.execute("SELECT COUNT(*),COUNT(price) FROM tea_experience_programs WHERE tea_house_id=?",
                              (sid,)).fetchone()
        if programs[0] and programs[1] < programs[0]:
            to_search.add("experience_program_price")
        # A known website is a lead, not proof it is still live or store-specific.
        priority = "known_website_first" if store["website_url"] else (
            "existing_public_source_first" if any(r["source_kind"] in
            {"visitseoul_local_raw","public_site_review"} and
            r["review_status"]!="identity_mismatch_hold" for r in review
            if int(r["tea_house_id"])==sid) else "search_if_needed")
        result.append(dict(tea_house_id=sid,name_ko=store["name_ko"],
            road_address=store["road_address"],known_website=store["website_url"] or "",
            priority=priority,review_first=";".join(sorted(to_review)),
            search_targets=";".join(sorted(to_search)),present_check_freshness=";".join(sorted(present)),
            search_target_count=len(to_search),
            initial_query=f'{store["name_ko"]} {store["road_address"]} 메뉴 가격 차 체험 영업시간',
            queue_status="pending_review_no_api"))
    ranks={"known_website_first":0,"existing_public_source_first":1,"search_if_needed":2}
    result.sort(key=lambda r:(ranks[r["priority"]],-r["search_target_count"],r["tea_house_id"]))
    print("Store-level queue:",len(result),dict(Counter(r["priority"] for r in result)))
    print("Target store-fields:",sum(r["search_target_count"] for r in result))
    print("One proposed initial query per store; search targets are not individually queued.")
    print("Public/website review first; query coverage not guaranteed.")
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=("review","plan"))
    parser.add_argument("--repo",type=Path,default=Path("."))
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--review",type=Path,default=DATA/"pilot_detail_local_review.csv")
    args=parser.parse_args()
    repo=args.repo.resolve()
    sys.path.insert(0,str(repo))
    from data_pipeline.quality.tavily_recommendation_pilot import load_plan,ro
    path=repo/DB
    original=hashlib.sha256(path.read_bytes()).hexdigest()
    with closing(ro(path)) as db:
        rows,refs,ids=load_plan(db,None)
        if len(ids)!=24:
            raise ValueError("Expected 24 in-scope pilots")
        review=local_review(repo,db,rows,refs,ids)
        if args.mode=="review":
            result=review
        else:
            saved=read_csv(repo/args.review)
            if [{k:str(v) for k,v in r.items()} for r in review]!=saved:
                raise ValueError("Review differs from current reconstruction; regenerate with new output")
            result=plan(db,rows,ids,review)
    write_csv(repo/args.output,result)
    if hashlib.sha256(path.read_bytes()).hexdigest()!=original:
        raise ValueError("Original DB changed")
    print("Output:",repo/args.output)
    print("Original DB SHA-256 unchanged: PASS | API calls: 0 | DB changes: none")

if __name__=="__main__":
    main()
