"""Offline pilot nearby-place screening; no network or persistent DB changes.

Candidate categories are a deliberately conservative local code allowlist,
not an exhaustive tourism classification. Straight-line distance is not a
walking route; provider points are not verified entrances.
"""

import argparse
import csv
import math
import re
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

PILOT = (240, 90, 247, 115, 241, 244, 74, 242, 122, 246, 83, 243,
         50, 55, 79, 91, 119, 186, 68, 62, 151, 61, 18, 63)
CATALOG = 'data_pipeline/data/processed/tourapi_seoul_extended_candidates.csv'
SOURCE_URL = 'https://www.data.go.kr/data/15101578/openapi.do'


def point(lat, lon):
    try:
        a, b = float(lat), float(lon)
        if 37.3 < a < 37.8 and 126.7 < b < 127.3:
            return a, b
    except (ValueError, TypeError, OverflowError):
        pass
    return None


def distance(a, b):
    p, q, u, v = map(math.radians, (*a, *b))
    x = math.sin((u-p)/2)**2 + math.cos(p)*math.cos(u)*math.sin((v-q)/2)**2
    return 6371000 * 2 * math.asin(math.sqrt(min(1, max(0, x))))


def building_key(address):
    m = re.search(r'([가-힣]+구)\s+([가-힣0-9·.\-]+(?:로|길))\s+(\d+(?:-\d+)?)', address or '')
    return m.groups() if m else None


def candidate_type(code):
    if code.startswith(('VE03', 'NA04')) or code in {'NA010200', 'NA030400', 'VE040300'}:
        return 'walk_candidate'
    if code in {'VE070100', 'VE070200', 'VE070300', 'VE070600', 'EX020400'}:
        return 'culture_candidate'
    return None


def write(path, rows):
    with path.open('x', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def build(repo, radius, per_type):
    db = repo / 'data_pipeline/database/tea_express_recommendation_v1.db'
    with closing(sqlite3.connect(db.resolve(strict=True).as_uri()+'?mode=ro', uri=True)) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute('PRAGMA query_only=ON')
        stores = {r['tea_house_id']: dict(r) for r in conn.execute('''
            SELECT h.tea_house_id,h.name_ko,h.road_address,h.latitude,h.longitude
            FROM tea_houses h JOIN recommendation_scope_candidates s USING(tea_house_id)
        ''') if r['tea_house_id'] in PILOT}
        if set(stores) != set(PILOT) or any(not point(s['latitude'], s['longitude']) for s in stores.values()):
            raise RuntimeError('Pilot scope or coordinate coverage changed; review before screening')
        owners = defaultdict(set)
        for r in conn.execute("SELECT tea_house_id,source_place_id FROM place_sources WHERE provider='tourapi'"):
            owners[str(r['source_place_id'])].add(r['tea_house_id'])

    with (repo / CATALOG).open(encoding='utf-8-sig', newline='') as stream:
        records = list(csv.DictReader(stream))
    if len({r['source_place_id'] for r in records}) != len(records):
        raise RuntimeError('Duplicate catalog content ID; resolve before screening')
    pois = []
    for r in records:
        kind = candidate_type(r['category_code'])
        loc = point(r['latitude'], r['longitude'])
        if r['content_type_id'] in {'12','14'} and kind and loc and r['name'] and r['source_place_id'].isdigit():
            pois.append((r, loc, kind))

    links, summary = [], []
    for sid in PILOT:
        s = stores[sid]
        origin = point(s['latitude'], s['longitude'])
        origin_key = building_key(s['road_address'])
        by_type = defaultdict(list)
        for r, loc, kind in pois:
            cid = r['source_place_id']
            if sid in owners[cid]:
                continue  # exact linked source identity is not a separate nearby destination
            meters = distance(origin, loc)
            if meters > radius:
                continue
            dest_key = building_key(r['road_address'])
            same_building = 'yes' if origin_key and dest_key and origin_key == dest_key else ('no' if origin_key and dest_key else 'unknown')
            status = 'same_building_or_coordinate_overlap_review' if same_building == 'yes' or meters < 10 else 'nearby_candidate_review'
            by_type[kind].append((meters, cid, r, loc, same_building, status))

        tally = Counter()
        for kind in ('walk_candidate', 'culture_candidate'):
            ordered = sorted(by_type[kind], key=lambda x: (x[0], x[1]))
            for rank, (meters, cid, r, loc, same_building, status) in enumerate(ordered, 1):
                shortlist = rank <= per_type
                tally[kind] += 1
                tally['shortlist'] += int(shortlist)
                links.append({
                    'tea_house_id': sid, 'name_ko': s['name_ko'], 'origin_address': s['road_address'],
                    'origin_latitude': origin[0], 'origin_longitude': origin[1],
                    'destination_content_id': cid, 'destination_name': r['name'],
                    'destination_address': r['road_address'], 'destination_latitude': loc[0],
                    'destination_longitude': loc[1], 'content_type_id': r['content_type_id'],
                    'category_code': r['category_code'], 'candidate_type': kind,
                    'straight_line_m': round(meters, 1), 'search_radius_m': radius,
                    'rank_within_type': rank, 'shortlisted': 'yes' if shortlist else 'no',
                    'same_building': same_building, 'review_status': status,
                    'origin_point_status': 'canonical_coordinate_not_verified_entrance',
                    'destination_point_status': 'provider_point_not_verified_entrance',
                    'route_status': 'not_checked', 'source_verification_status': 'unverified',
                    'source_url': SOURCE_URL, 'source_file': CATALOG,
                    'source_collected_at': r['collected_at'], 'source_modified_at_raw': r['source_modified_at'],
                })
        summary.append({'tea_house_id': sid, 'name_ko': s['name_ko'], 'radius_m': radius,
                        'walk_candidates': tally['walk_candidate'], 'culture_candidates': tally['culture_candidate'],
                        'total_candidates': tally['walk_candidate']+tally['culture_candidate'],
                        'shortlisted': tally['shortlist'], 'route_verified': 0})
    if len({(r['tea_house_id'],r['destination_content_id']) for r in links}) != len(links):
        raise RuntimeError('Duplicate origin/destination content link')
    return records, pois, links, summary


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo', required=True, type=Path)
    p.add_argument('--output', required=True, type=Path)
    p.add_argument('--summary', required=True, type=Path)
    p.add_argument('--radius-m', default=500, type=int)
    p.add_argument('--per-type', default=3, type=int)
    a = p.parse_args()
    if a.radius_m <= 0 or a.per_type <= 0:
        p.error('radius and per-type must be positive')
    if a.output.resolve() == a.summary.resolve() or a.output.exists() or a.summary.exists():
        p.error('Output paths must be different and must not already exist')
    records, pois, links, summary = build(a.repo.resolve(strict=True), a.radius_m, a.per_type)
    if not links:
        raise RuntimeError('No candidate links; inspect filters before writing')
    write(a.output, links)
    write(a.summary, summary)
    print('Pilot origins:', len(summary), '| Catalog rows:', len(records))
    print('Filtered destinations:', len(pois), dict(Counter(x[2] for x in pois)))
    print('Radius (straight-line m):', a.radius_m)
    print('Candidate links:', len(links), dict(Counter(r['candidate_type'] for r in links)))
    print('Unique destination content IDs:', len({r['destination_content_id'] for r in links}))
    print('Origins with candidate:', sum(r['total_candidates'] > 0 for r in summary))
    print('Origins with walk candidate:', sum(r['walk_candidates'] > 0 for r in summary))
    print('Origins with culture candidate:', sum(r['culture_candidates'] > 0 for r in summary))
    print('Shortlisted links:', sum(r['shortlisted']=='yes' for r in links))
    print('Review status:', dict(Counter(r['review_status'] for r in links)))
    print('Route-verified: 0 | API calls: 0 | DB changes: none')
    print('Candidate file:', a.output.resolve())
    print('Summary file:', a.summary.resolve())


if __name__ == '__main__':
    main()
