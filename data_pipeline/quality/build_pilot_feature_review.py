"""Read-only, manually curated Phase 1 feature candidate review.

No network calls, database writes, or automatic criterion evaluation.
Run with the Tea-Express repository root as --repo. The CSV is a review
queue; it is not permission to promote any observation to canonical facts.
"""

import argparse
import csv
import hashlib
import json
import sqlite3
from collections import Counter
from pathlib import Path


PILOT_IDS = {240, 90, 247, 115, 241, 244, 74, 242, 122, 246, 83, 243,
             50, 55, 79, 91, 119, 186, 68, 62, 151, 61, 18, 63}

# Source-specific, manually reviewed proposals. Anchors must still be found
# in the original overview at execution time. These are not LLM evaluations.
PLAN = [
    (240, '3567063', 'venue_features', 'venue', ['garden', 'rooftop', 'bukchon_and_gyeongbokgung_view'], ['정원', '루프탑', '전망']),
    (240, '3567063', 'tea_features', 'venue:tea_range', {'type': 'traditional_ingredient_blends'}, ['전통 재료로 블렌딩한 차']),
    (90, '3446417', 'atmosphere', 'venue', ['cozy_interior'], ['아늑한 인테리어']),
    (115, '2782690', 'venue_features', 'venue', ['foot_bath'], ['족욕을 즐길 수']),
    (115, '2782690', 'tea_features', 'venue:selection', {'type': 'personalized_tea_selection'}, ['나에게 맞는 차를 골라']),
    (241, '2718865', 'tea_features', 'venue:explanation', {'type': 'owner_explanation', 'topic': 'ssanghwa_tea'}, ['쌍화차', '사장님의 친절한 설명']),
    (244, '2941249', 'tea_features', 'venue:tea_range', {'type': 'tea_range', 'reported_range': 'six_major_tea_categories'}, ['6대 차류']),
    (74, '1945693', 'venue_features', 'venue', ['hanok', 'wooden_veranda', 'garden_view'], ['한옥', '툇마루', '정원']),
    (74, '1945693', 'tea_features', 'venue:tea_range', {'type': 'tea_range', 'traditional_korean_tea_count': 15}, ['15종의 우리나라 전통차']),
    (122, '130648', 'venue_features', 'venue', ['hanok_style_interior'], ['한옥인테리어']),
    (83, '1063408', 'venue_features', 'venue', ['ondol_floor'], ['온돌바닥']),
    (243, '4156031', 'tea_features', 'venue:preparation', {'type': 'on_site_tea_preparation'}, ['전통차를 매장에서 우려내']),
    (50, '3458259', 'venue_features', 'venue', ['han_river_view'], ['한강뷰']),
]


def js(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def source_index(raw):
    result = {}
    for path in sorted(raw.rglob('tourapi_recommendation_pilot*.json')):
        data = json.loads(path.read_text(encoding='utf-8-sig'))
        for si, store in enumerate(data['stores']):
            sid = store['store']['tea_house_id']
            if sid not in PILOT_IDS:
                continue
            for oi, observation in enumerate(store.get('observations', [])):
                response = observation.get('detailCommon2', {})
                for ri, record in enumerate(response.get('records', [])):
                    key = (sid, str(observation['content_id']))
                    entry = (path, si, oi, ri, observation, response, record)
                    result.setdefault(key, []).append(entry)
    return result


def build(repo):
    raw = repo / 'data_pipeline/data/raw'
    db = repo / 'data_pipeline/database/tea_express_recommendation_v1.db'
    index = source_index(raw)
    rows = []
    with sqlite3.connect(db.resolve(strict=True).as_uri() + '?mode=ro', uri=True) as conn:
        conn.row_factory = sqlite3.Row
        assert conn.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
        assert not conn.execute('PRAGMA foreign_key_check').fetchall()
        scope = {row[0] for row in conn.execute('SELECT tea_house_id FROM recommendation_scope_candidates')}
        if not PILOT_IDS <= scope:
            raise RuntimeError(f'Pilot IDs outside recommendation scope: {PILOT_IDS - scope}')
        for sid, cid, attribute, scope_key, value, anchors in PLAN:
            candidates = index.get((sid, cid), [])
            matches = [e for e in candidates if all(a in (e[-1].get('overview') or '') for a in anchors)]
            if not matches:
                raise RuntimeError(f'Original evidence anchors missing for {sid}/{cid}/{attribute}')
            path, si, oi, ri, obs, response, record = max(matches, key=lambda e: e[-2].get('collected_at', ''))
            if str(record.get('contentid')) != cid:
                raise RuntimeError(f'Content ID mismatch: {sid}/{cid}')
            link = conn.execute('SELECT source_record_id, source_url FROM place_sources WHERE tea_house_id=? AND provider=? AND source_place_id=?', (sid, 'tourapi', cid)).fetchall()
            if len(link) != 1:
                raise RuntimeError(f'Expected exactly one DB source link: {sid}/{cid}')
            house = conn.execute('SELECT name_ko FROM tea_houses WHERE tea_house_id=?', (sid,)).fetchone()
            existing = conn.execute('SELECT attribute_name, scope_key, attribute_value_json FROM tea_house_attributes WHERE tea_house_id=? ORDER BY attribute_id', (sid,)).fetchall()
            exact = next((e for e in existing if e[0] == attribute and e[1] == scope_key), None)
            if exact:
                status = 'duplicate' if exact[2] is not None and json.loads(exact[2]) == value else 'existing_value_review'
            else:
                status = 'new_candidate'
            copyright_code = record.get('cpyrhtDivCd') or 'unspecified'
            rows.append({
                'tea_house_id': sid,
                'name_ko': house[0],
                'attribute_name': attribute,
                'scope_key': scope_key,
                'attribute_value_json': js(value),
                'comparison_status': status,
                'existing_attribute_keys': js([{'attribute_name': e[0], 'scope_key': e[1]} for e in existing]),
                'provider': 'tourapi',
                'source_record_id': link[0]['source_record_id'],
                'source_url': link[0]['source_url'],
                'source_file': path.relative_to(raw).as_posix(),
                'content_id': cid,
                'content_type_id': record.get('contenttypeid'),
                'store_index': si,
                'observation_index': oi,
                'record_index': ri,
                'endpoint': 'detailCommon2',
                'raw_field': 'overview',
                'overview_sha256': hashlib.sha256(record['overview'].encode('utf-8')).hexdigest(),
                'collected_at': response.get('collected_at'),
                'source_modified_at_raw': record.get('modifiedtime'),
                'copyright_code': copyright_code,
                'raw_identity_status': obs.get('identity_status'),
                'review_status': 'pending_review',
                'usage_status': 'pending_license_review',
                'source_verification_status': 'unverified',
                'branch_match_status': 'unchecked',
                'freshness_status': 'unchecked',
            })
    if len({(r['tea_house_id'], r['attribute_name'], r['scope_key']) for r in rows}) != len(rows):
        raise RuntimeError('Duplicate candidate key in review plan')
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    if args.output.suffix.lower() != '.csv':
        parser.error('--output must be a .csv path')
    rows = build(args.repo.resolve(strict=True))
    # Exclusive creation: never overwrite a reviewed CSV on reruns.
    with args.output.open('x', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    with args.output.open(encoding='utf-8-sig', newline='') as stream:
        reread = list(csv.DictReader(stream))
    if len(reread) != len(rows):
        raise RuntimeError('CSV verification failed')
    for row in reread:
        json.loads(row['attribute_value_json'])
    print(f'Pilot scope: {len(PILOT_IDS)} stores')
    print(f'Review rows: {len(rows)}; stores: {len({r["tea_house_id"] for r in rows})}')
    print('Comparison:', dict(Counter(r['comparison_status'] for r in rows)))
    print('Attributes:', dict(Counter(r['attribute_name'] for r in rows)))
    print('All rows require review; no database changes or API calls.')
    print('Output:', args.output.resolve())


if __name__ == '__main__':
    main()
