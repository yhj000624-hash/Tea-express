"""Small, read-only Visit Seoul extraction experiment; no persistent web data."""
import re
import sqlite3
import time
import unicodedata
from contextlib import closing
from pathlib import Path
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

DB_DIR = Path("data_pipeline/database")
ORIGIN = "https://korean.visitseoul.net"
ROBOTS_URL = ORIGIN + "/robots.txt"
USER_AGENT = "Tea-Express-Research/1.0"
FIELDS = ("주소", "전화번호", "이용시간", "휴무일", "운영 요일", "대표메뉴", "이용요금", "웹사이트")
# Curated detail pages; do not crawl /search, reviews, images or linked sites.
TARGETS = (
    ("sbiz_public_data", "MA010120220800009105", "지대방", "인사동길 33",
     ORIGIN + "/attractions/%EC%A7%80%EB%8C%80%EB%B0%A9/KOP013751"),
    ("sbiz_public_data", "MA010120220804681493", "차마시는뜰", "북촌로11나길 26",
     ORIGIN + "/restaurants/Cha-teul/KOP139gfg"),
    ("seoul_license", "3000000:3000000-104-2005-00002", "아름다운차박물관", "인사동길 19-11",
     ORIGIN + "/attractions/%EC%95%84%EB%A6%84%EB%8B%A4%EC%9A%B4-%EC%B0%A8%EB%B0%95%EB%AC%BC%EA%B4%80/KOP004467"),
)

def read_only(path):
    if not path.is_file():
        raise FileNotFoundError(path)
    conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn

def audit_previous_reviews():
    with closing(read_only(DB_DIR / "tea_express_screened_candidates.db")) as current:
        index = {(r["provider"], r["source_place_id"]): r for r in current.execute(
            "SELECT provider, source_place_id, tea_house_id, source_name, source_address FROM place_sources"
        )}
    matches = set()
    with closing(read_only(DB_DIR / "tea_express_verified.db")) as previous:
        reviewed = previous.execute("""
            SELECT s.provider, s.source_place_id, s.source_name, s.source_address,
                   e.observed_value AS category, e.source_type, e.source_url, e.checked_at
            FROM place_sources AS s JOIN detail_evidence AS e
              ON s.tea_house_id = e.tea_house_id
            WHERE e.field_name = 'category' AND s.provider = 'sbiz_public_data'
        """).fetchall()
        for r in reviewed:
            key = (r["provider"], r["source_place_id"])
            now = index.get(key)
            if (now is not None and now["source_name"] == r["source_name"]
                    and now["source_address"] == r["source_address"]):
                matches.add(key)
                print(f"Reusable review: {r['source_name']} | {r['category']} | canonical ID {now['tea_house_id']}")
            else:
                print(f"Hold prior review (identity mismatch/missing): {r['source_name']}")
    print(f"Prior review records: {len(reviewed)}")
    print(f"Exact reusable source identities: {len(matches)}")
    print("Prior reviews copied: 0 (read-only audit)")
    return index

def normalize_name(value):
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", value or "").casefold())

def address_matches(expected, observed):
    # Require exact road and building-number boundary, not a match to e.g. 33-1.
    road, number = expected.rsplit(" ", 1)
    return bool(re.search(re.escape(road) + r"\s+" + re.escape(number) + r"(?![\d-])", observed or ""))

def extract(html):
    soup = BeautifulSoup(html, "html.parser")
    title = soup.select_one("h2.h2")
    values = {label: [] for label in FIELDS}
    for dt in soup.select("dt"):
        key = dt.get_text(" ", strip=True)
        if key not in values:
            continue
        dd = dt.find_next_sibling()
        if dd is None or dd.name != "dd":
            continue
        if key == "웹사이트":
            a = dd.find("a", href=True)
            value = a["href"].strip() if a else ""
        else:
            value = dd.get_text(" ", strip=True)
        if value and value not in values[key]:
            values[key].append(value)
    conflicts = [k for k, v in values.items() if len(v) > 1]
    result = {k: v[0] if len(v) == 1 else None for k, v in values.items()}
    return title.get_text(" ", strip=True) if title else None, result, conflicts

def fetch(session, url):
    response = session.get(url, timeout=10, allow_redirects=False)
    if response.status_code == 429:
        raise RuntimeError("HTTP 429: stopping; no retry or bypass.")
    if response.status_code != 200:
        raise RuntimeError(f"Expected HTTP 200, got {response.status_code}; no redirect/retry.")
    return response

def main():
    print("=== Reusable prior reviews ===")
    index = audit_previous_reviews()
    print("\n=== Visit Seoul batch dry run ===")
    successful = 0
    requests_made = 0
    with requests.Session() as session:
        session.headers.update({"User-Agent": USER_AGENT})
        requests_made += 1
        robots_response = fetch(session, ROBOTS_URL)
        robots = RobotFileParser()
        robots.parse(robots_response.text.splitlines())
        delay = max(2.0, robots.crawl_delay(USER_AGENT) or 0)
        rate = robots.request_rate(USER_AGENT)
        if rate and rate.requests > 0:
            delay = max(delay, rate.seconds / rate.requests)
        for provider, sid, expected_name, expected_address, url in TARGETS:
            print("\n" + "=" * 50)
            print("Target:", expected_name)
            print("Evidence URL:", url)
            current = index.get((provider, sid))
            if current is None or not address_matches(expected_address, current["source_address"]):
                print("Skipped: candidate source missing or address mismatch")
                continue
            if not robots.can_fetch(USER_AGENT, url):
                print("Skipped: robots.txt disallows this URL")
                continue
            time.sleep(delay)
            requests_made += 1
            try:
                response = fetch(session, url)
                title, fields, conflicts = extract(response.content)
            except (requests.RequestException, RuntimeError) as error:
                print(f"Fetch failed: {error}")
                print("Stopping this batch to avoid repeated failed requests.")
                break
            print("HTTP status:", response.status_code)
            print("Page name:", title)
            identity_ok = bool(title and normalize_name(expected_name) in normalize_name(title)
                               and address_matches(expected_address, fields["주소"]))
            print("Name and road-address check:", "passed" if identity_ok else "hold")
            if conflicts:
                print("Conflicting fields:", ", ".join(conflicts))
            if not identity_ok:
                print("Page held; no values accepted.")
                continue
            successful += 1
            for key, value in fields.items():
                print(f"{key}: {value}")
    print("\n=== Dry-run summary ===")
    print(f"Targets: {len(TARGETS)}")
    print(f"Identity checks passed: {successful}")
    print(f"HTTP requests attempted (including robots): {requests_made}")
    print("Persistent web storage: disabled")
    print("DB writes: 0")

if __name__ == "__main__":
    main()
