"""Audit/stage TourAPI pilot observations without changing canonical facts.

Default: read-only audit + local review CSV. --apply: add only unverified
recommendation evidence/field states, transactionally. No external API calls.
"""
import argparse
import csv
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "database/tea_express_recommendation_v1.db"
RAW = ROOT / "data/raw"
PROCESSED = ROOT / "data/processed"
DATASET_URL = "https://www.data.go.kr/data/15101578/openapi.do"
PILOT = {240, 90, 247, 115, 241, 244, 74, 79, 242, 122, 246, 83,
         91, 119, 186, 245, 68, 243, 62, 50, 151, 55, 61, 18, 63}
COMMON = {"tel": "phone", "homepage": "website_url",
          "mapy": "latitude", "mapx": "longitude"}
INTRO = {
    "opentimefood": "opening_hours", "usetimeculture": "opening_hours",
    "usetime": "opening_hours", "opentime": "opening_hours",
    "restdatefood": "closed_days", "restdateculture": "closed_days",
    "restdate": "closed_days", "restdateshopping": "closed_days",
    "firstmenu": "menu", "treatmenu": "menu",
    "infocenter": "phone", "infocenterfood": "phone",
    "infocenterculture": "phone", "infocentershopping": "phone",
    "parkingfood": "parking_available", "parking": "parking_available",
    "parkingculture": "parking_available", "parkingshopping": "parking_available",
    "reservationfood": "reservation_available",
}
# Specific pilot observations selected by reading the supplied overview records.
# Exact anchors must be present in the local API response. Store factual proposals
# only; do not copy overview prose or infer evaluation statuses.
SEMANTIC = {
    "3567063": [
        ("1층 티하우스 찻집", "tea_centric_venue", True),
    ],
    "2782690": [
        ("티클래스는 예약제로 운영된다", "experience_program",
         {"label": "tea class", "reservation_required": True,
          "participation_method": None, "korean_tea_context": None}),
    ],
    "130648": [
        ("도자기 작품도 전시한다", "onsite_cultural_activity",
         {"type": "ceramics exhibition"}),
        ("차 문화와 관련된 다기류", "onsite_cultural_activity",
         {"type": "tea culture objects exhibition"}),
        ("차분하고 고요한 분위기", "quiet_environment",
         {"reported_description": "quiet"}),
    ],
    "2969267": [
        ("기본 시음은 3~4가지 차를 마실 수 있다", "tasting_program",
         {"label": "basic tea tasting", "tea_count_min": 3, "tea_count_max": 4}),
        ("1시간이 기본이며, 예약은 네이버 예약", "tasting_format",
         {"program_label": "basic tea tasting", "duration_minutes": 60,
          "booking_channel": "Naver"}),
        ("차와 관련된 클래스를 운영하고 있다", "experience_program",
         {"label": "tea class", "participation_method": None}),
    ],
    "4135915": [
        ("내부 좌석 구역", "dine_in_seating", True),
        ("온천수에 발을 담그고 쉬어 갈 수 있다", "relaxed_stay",
         {"reported_activity": "foot bath"}),
    ],
    "4156031": [
        ("일행이 많아도 둘러앉을 수 있는 자리", "group_seating",
         {"group_seating_reported": True, "capacity": None}),
    ],
}
HOUSE_FIELDS = {"phone", "website_url", "latitude", "longitude"}
DETAIL_FIELDS = {"opening_hours", "closed_days", "menu", "parking_available",
                 "reservation_available"}


def js(v):
    return json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def decode(v):
    if isinstance(v, str):
        try:
            return json.loads(v)
        except (ValueError, TypeError):
            return v
    return v


def missing(v):
    return v is None or v == "" or v == "unknown" or v == [] or v == {}


def comparable(v):
    # Only basic text normalization, not semantic equivalence of schedules.
    if isinstance(v, str):
        return re.sub(r"\s+", "", v).casefold()
    return v


def equal(a, b):
    if missing(a) or missing(b):
        return False
    return comparable(a) == comparable(b)


def val(field, raw):
    if raw is None or not str(raw).strip():
        return None
    raw = str(raw).strip()
    if field in {"latitude", "longitude"}:
        try:
            n = float(raw)
            limit = 90 if field == "latitude" else 180
            return n if -limit <= n <= limit else None
        except ValueError:
            return None
    if field in {"parking_available", "reservation_available"}:
        if raw == "가능":
            return "yes"
        if raw in {"불가능", "불가"}:
            return "no"
        # Preserve qualified or ambiguous descriptions as observations.
    return raw


def latest_entries(paths):
    selected = {}
    for path in sorted(paths, key=lambda p: p.stem.rsplit("_", 1)[-1]):
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        for store in data["stores"]:
            sid = int(store["store"]["tea_house_id"])
            if sid not in PILOT:
                continue
            for entry in store.get("observations", []):
                cid = str(entry.get("content_id") or "")
                if not cid.isdigit():
                    continue
                common = entry.get("detailCommon2", {})
                exact = [r for r in common.get("records", [])
                         if str(r.get("contentid")) == cid]
                if len(exact) != 1:
                    continue
                # Filenames carry UTC timestamps; prefer latest successful common record.
                selected[(sid, cid)] = (path, store, entry, exact[0])
    return selected


def observations(path, store, entry, common):
    sid = int(store["store"]["tea_house_id"])
    cid = str(entry["content_id"])
    branch = entry.get("identity_status", "identity_review_required")
    ctype = str(entry.get("content_type_id") or common.get("contenttypeid") or "")
    copyright_code = common.get("cpyrhtDivCd") or ""
    scope = "shopping_scope_review" if ctype == "38" else "venue_scope_review"

    def record(field, value, endpoint, raw_field, response, index=0):
        if missing(value):
            return None
        return dict(tea_house_id=sid, name=store["store"]["name_ko"],
                    content_id=cid, content_type_id=ctype, identity_status=branch,
                    scope_status=scope, field_name=field, observed_value=value,
                    endpoint=endpoint, raw_field=raw_field, record_index=index,
                    source_file=path.name, collected_at=response.get("collected_at"),
                    modifiedtime=common.get("modifiedtime"),
                    copyright_code=copyright_code)

    common_response = entry["detailCommon2"]
    common_index = common_response["records"].index(common)
    for raw_field, field in COMMON.items():
        obs = record(field, val(field, common.get(raw_field)), "detailCommon2",
                     raw_field, common_response, common_index)
        if obs:
            yield obs
    # Stage a candidate source link; never create a place_sources record here.
    if entry.get("link_origin") == "search_match_candidate":
        yield record("tourapi_content_id", cid, "detailCommon2", "contentid", common_response, common_index)

    intro = entry.get("detailIntro2", {})
    for index, row in enumerate(intro.get("records", [])):
        if str(row.get("contentid")) != cid:
            continue
        for raw_field, field in INTRO.items():
            obs = record(field, val(field, row.get(raw_field)), "detailIntro2",
                         raw_field, intro, index)
            if obs:
                yield obs

    # Admission and program fees are different; zero admission is NEVER tea price.
    repeated = entry.get("detailInfo2", {})
    for index, row in enumerate(repeated.get("records", [])):
        if str(row.get("contentid")) == cid and row.get("infoname") == "입장료" and row.get("infotext") == "무료":
            yield record("admission_fee", {"amount": 0, "currency": "KRW",
                         "scope": "admission_only"}, "detailInfo2", "infotext",
                         repeated, index)
    overview = common.get("overview") or ""
    for anchor, field, value in SEMANTIC.get(cid, []):
        if anchor in overview:
            # Store pointer to the original record, not the prose/anchor.
            yield record(field, value, "detailCommon2", "overview", common_response, common_index)


def current(conn, sid, field):
    if field in HOUSE_FIELDS:
        row = conn.execute(f"SELECT {field} FROM tea_houses WHERE tea_house_id=?", (sid,)).fetchone()
        return row[0] if row else None
    if field in DETAIL_FIELDS:
        row = conn.execute(f"SELECT {field} FROM tea_house_details WHERE tea_house_id=?", (sid,)).fetchone()
        return decode(row[0]) if row else None
    if field == "tourapi_content_id":
        rows = conn.execute("SELECT source_place_id FROM place_sources WHERE tea_house_id=? AND provider='tourapi'", (sid,)).fetchall()
        return [r[0] for r in rows] or None
    return None


def comparison(conn, obs):
    sid, field, value = obs["tea_house_id"], obs["field_name"], obs["observed_value"]
    existing = current(conn, sid, field)
    if equal(existing, value) or (field in {"menu", "tourapi_content_id"} and isinstance(existing, list)
                                  and any(equal(v, value) for v in existing)):
        return "existing_value", existing
    rows = conn.execute("SELECT observed_value FROM detail_evidence WHERE tea_house_id=? AND field_name=?", (sid, field))
    if any(equal(decode(r[0]), value) for r in rows):
        return "existing_legacy_evidence", existing
    if field not in HOUSE_FIELDS | DETAIL_FIELDS | {"tourapi_content_id"}:
        return "new_observation_review", existing
    if missing(existing):
        return "missing_canonical_value", existing
    return "nonidentical_value_review", existing


def note(obs):
    # No key or API query URL, no raw overview text. Dataset URL identifies
    # the provider, while this locator identifies the actual raw observation.
    return js({k: obs[k] for k in ("content_id", "content_type_id", "identity_status",
                "scope_status", "endpoint", "raw_field", "record_index",
                "source_file", "modifiedtime", "copyright_code")})


def add_pending(conn, obs):
    sid, field = obs["tea_house_id"], obs["field_name"]
    state = conn.execute("""SELECT field_state_id FROM recommendation_field_states
        WHERE tea_house_id=? AND field_name=? AND menu_item_id IS NULL
          AND program_id IS NULL AND attribute_id IS NULL""", (sid, field)).fetchone()
    if state:
        state_id = state[0]
    else:
        cur = conn.execute("""INSERT INTO recommendation_field_states
            (tea_house_id,field_name,collection_status,last_attempted_at)
            VALUES (?,?,'collected',?)""", (sid, field, obs["collected_at"]))
        state_id = cur.lastrowid
    value_json, ref = js(obs["observed_value"]), note(obs)
    if conn.execute("""SELECT 1 FROM recommendation_evidence
        WHERE field_state_id=? AND source_type='tourapi'
          AND observed_value_json=? AND reference_note=?""",
        (state_id, value_json, ref)).fetchone():
        return False
    conn.execute("""INSERT INTO recommendation_evidence
        (field_state_id,observed_value_json,source_type,source_url,reference_note,
         collected_at,source_verification_status,branch_match_status,quote_verification_status)
        VALUES (?,?,'tourapi',?,?,?,'unverified','uncertain','unchecked')""",
        (state_id, value_json, DATASET_URL, ref, obs["collected_at"]))
    # Existing verified/rejected states and other metadata are untouched.
    conn.execute("""UPDATE recommendation_field_states SET collection_status='collected',
        last_attempted_at=COALESCE(?,last_attempted_at),
        updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now')
        WHERE field_state_id=? AND verification_status='unverified'
          AND collection_status IN ('not_collected','not_found')""",
        (obs["collected_at"], state_id))
    return True


def run(conn, entries, apply):
    rows, counts = [], Counter()
    seen = set()
    for (sid, cid), parts in entries.items():
        if not conn.execute("SELECT 1 FROM tea_houses WHERE tea_house_id=?", (sid,)).fetchone():
            raise ValueError(f"Unknown tea_house_id {sid}")
        for obs in observations(*parts):
            # Deduplicate identical field values from the same raw locator.
            key = (sid, cid, obs["field_name"], js(obs["observed_value"]), note(obs))
            if key in seen:
                continue
            seen.add(key)
            status, existing = comparison(conn, obs)
            counts[status] += 1
            if status in {"existing_value", "existing_legacy_evidence"}:
                action = "skip_already_known"
            elif apply:
                action = "staged_unverified" if add_pending(conn, obs) else "skip_already_staged"
            else:
                action = "would_stage_unverified"
            counts[action] += 1
            rows.append({**obs, "observed_value": js(obs["observed_value"]),
                         "canonical_value": js(existing), "comparison": status,
                         "action": action})
    return rows, counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--db", type=Path, default=DB)
    parser.add_argument("--raw-dir", type=Path, default=RAW)
    parser.add_argument("--output-dir", type=Path, default=PROCESSED)
    args = parser.parse_args()
    if not args.db.is_file():
        raise FileNotFoundError(args.db)
    paths = list(args.raw_dir.glob("tourapi_recommendation_pilot_*.json"))
    if not paths:
        raise FileNotFoundError("No TourAPI pilot JSON files")
    entries = latest_entries(paths)
    if not entries:
        raise RuntimeError("No valid content records found")
    mode = "rw" if args.apply else "ro"
    args.output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output = args.output_dir / f"tourapi_recommendation_review_{stamp}.csv"
    with closing(sqlite3.connect(args.db.resolve().as_uri() + "?mode=" + mode, uri=True)) as conn:
        conn.execute("PRAGMA foreign_keys=ON")
        if args.apply:
            conn.execute("BEGIN IMMEDIATE")
        try:
            rows, counts = run(conn, entries, args.apply)
            if conn.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise RuntimeError("Integrity check failed")
            violations = conn.execute("PRAGMA foreign_key_check").fetchall()
            if violations:
                raise RuntimeError(f"Foreign key violations: {len(violations)}")
            if not rows:
                raise RuntimeError("No observations extracted")
            with output.open("x", encoding="utf-8-sig", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            if args.apply:
                conn.commit()
        except BaseException:
            conn.rollback()
            raise
    print("=== TourAPI recommendation review ===")
    print("Raw files examined:", len(paths))
    print("Selected content records:", len(entries))
    print("Selected venues:", len({sid for sid, _ in entries}))
    for key, count in sorted(counts.items()):
        print(f"{key}: {count}")
    print("Integrity: ok")
    print("Foreign key violations: 0")
    print("Canonical modifications: None")
    print("Review CSV:", output)
    print("APPLIED: unverified observations only" if args.apply else
          "DRY RUN: database opened read-only; no database changes")


if __name__ == "__main__":
    main()
