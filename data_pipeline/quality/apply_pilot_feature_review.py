"""Approve and promote the 13 manually reviewed Tea-Express pilot facts.

Default: read-only dry run on an in-memory copy. Explicit --apply creates a
SQLite backup and uses one transaction on the recommendation DB only.
Source verification means verification against the collected local snapshot,
not verification of current availability. No image, overview prose or API call.
"""

import argparse
import csv
import hashlib
import json
import sqlite3
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from build_pilot_feature_review import build

TABLES = ('tea_house_attributes', 'recommendation_field_states', 'recommendation_evidence')
POLICY_URL = 'https://www.data.go.kr/data/15101578/openapi.do'
SCOPE_CORRECTION = (240, 'venue_features', 'venue')
CORRECTED_VALUE = ['garden', 'third_floor_rooftop', 'rooftop_bukchon_and_gyeongbokgung_view']


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def js(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def sha256(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def check(conn):
    if conn.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
        raise RuntimeError('Integrity check failed')
    if conn.execute('PRAGMA foreign_key_check').fetchall():
        raise RuntimeError('Foreign key check failed')


def counts(conn):
    return {t: conn.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0] for t in TABLES}


def approved_rows(repo, review):
    with review.open(encoding='utf-8-sig', newline='') as stream:
        actual = list(csv.DictReader(stream))
    expected = [{k: '' if v is None else str(v) for k, v in row.items()} for row in build(repo)]
    # These two comparison fields can change after a successful promotion.
    dynamic = {'comparison_status', 'existing_attribute_keys'}
    stable = lambda row: {k: v for k, v in row.items() if k not in dynamic}
    if len(actual) != 13 or [stable(r) for r in actual] != [stable(r) for r in expected]:
        raise RuntimeError('Input review differs from the original 13 source-validated candidates.')
    rows = []
    for row in actual:
        row = dict(row)
        key = (int(row['tea_house_id']), row['attribute_name'], row['scope_key'])
        scope_note = 'Fact from the branch-local TourAPI snapshot; present-day availability not verified.'
        if key == SCOPE_CORRECTION:
            raw = repo / 'data_pipeline/data/raw' / row['source_file']
            doc = json.loads(raw.read_text(encoding='utf-8-sig'))
            source = doc['stores'][int(row['store_index'])]['observations'][int(row['observation_index'])]['detailCommon2']['records'][int(row['record_index'])]
            if not all(anchor in source['overview'] for anchor in ('1층 티하우스', '3층 루프탑', '북촌과 경복궁')):
                raise RuntimeError('Rooftop scope correction cannot be verified against source.')
            row['attribute_value_json'] = js(CORRECTED_VALUE)
            scope_note = 'Tea house on floor 1; rooftop view on floor 3 of the same building. Tea service or seating on the rooftop is not established.'
        row['scope_note'] = scope_note
        rows.append(row)
    if len({(r['tea_house_id'], r['attribute_name'], r['scope_key']) for r in rows}) != 13:
        raise RuntimeError('Duplicate approval key')
    return rows


def provenance(row):
    note = {k: row[k] for k in ('source_file', 'source_record_id', 'content_id', 'content_type_id',
        'store_index', 'observation_index', 'record_index', 'endpoint', 'raw_field',
        'overview_sha256', 'source_modified_at_raw', 'copyright_code', 'raw_identity_status', 'scope_note')}
    note.update({'review_decision': 'approve_structured_fact_only',
                 'source_checks': 'local_snapshot_and_branch_link',
                 'usage_policy_url': POLICY_URL,
                 'usage_scope': 'structured factual attributes only; no image or overview reproduction',
                 'freshness': 'unchecked'})
    return js(note)


def promote(conn, rows):
    tally = Counter()
    for row in rows:
        sid = int(row['tea_house_id'])
        key = (sid, row['attribute_name'], row['scope_key'])
        value = row['attribute_value_json']
        ref = provenance(row)
        source = conn.execute('''SELECT tea_house_id, provider, source_place_id FROM place_sources
            WHERE source_record_id=?''', (int(row['source_record_id']),)).fetchone()
        if source != (sid, 'tourapi', row['content_id']):
            raise RuntimeError(f'Source linkage changed for {key}')
        existing = conn.execute('''SELECT attribute_id, attribute_value_json FROM tea_house_attributes
            WHERE tea_house_id=? AND attribute_name=? AND scope_key=?''', key).fetchone()
        if existing:
            aid, prior = existing
            if prior is None or json.loads(prior) != json.loads(value):
                raise RuntimeError(f'Existing value conflict for {key}; no overwrite permitted')
            exact = conn.execute('''SELECT 1 FROM recommendation_field_states s JOIN recommendation_evidence e USING(field_state_id)
                WHERE s.tea_house_id=? AND s.attribute_id=? AND s.field_name='attribute_value_json'
                  AND s.verification_status='verified' AND e.observed_value_json=? AND e.reference_note=?
                  AND e.source_verification_status='verified' AND e.branch_match_status='matched' ''',
                (sid, aid, value, ref)).fetchone()
            if not exact:
                raise RuntimeError(f'Existing attribute without identical approved evidence: {key}')
            tally['already_applied'] += 1
            continue
        aid = conn.execute('''INSERT INTO tea_house_attributes
            (tea_house_id, attribute_name, scope_key, attribute_value_json) VALUES (?, ?, ?, ?)''', (*key, value)).lastrowid
        fsid = conn.execute('''INSERT INTO recommendation_field_states
            (tea_house_id, attribute_id, field_name, collection_status, verification_status,
             conflict_status, freshness_status, applicability_status)
            VALUES (?, ?, 'attribute_value_json', 'collected', 'verified', 'no_known_conflict', 'unchecked', 'applicable')''', (sid, aid)).lastrowid
        conn.execute('''INSERT INTO recommendation_evidence
            (field_state_id, observed_value_json, source_type, source_url, reference_note, collected_at,
             checked_at, source_verification_status, branch_match_status, quote_verification_status)
            VALUES (?, ?, 'tourapi', ?, ?, ?, ?, 'verified', 'matched', 'not_applicable')''',
            (fsid, value, row['source_url'] or None, ref, row['collected_at'] or None, now()))
        tally['inserted'] += 1
    return tally


def transaction(conn, rows, *, commit=False):
    conn.execute('PRAGMA foreign_keys=ON')
    conn.execute('BEGIN IMMEDIATE')
    try:
        check(conn)
        before = counts(conn)
        result = promote(conn, rows)
        after = counts(conn)
        n = result['inserted']
        if any(after[t] - before[t] != n for t in TABLES):
            raise RuntimeError('Unexpected row-count delta')
        check(conn)
        second = promote(conn, rows)
        if second['inserted'] or second['already_applied'] != len(rows) or counts(conn) != after:
            raise RuntimeError('Idempotence check failed')
        check(conn)
        for t in TABLES:
            print(f'{t}: {before[t]} -> {after[t]} (+{n})')
        print('Promotion:', dict(result))
        print('Second pass: PASS; Integrity / foreign keys: PASS')
        if commit:
            conn.commit()
        else:
            conn.rollback()
            if counts(conn) != before:
                raise RuntimeError('Dry-run rollback failed')
            print('Rollback: PASS')
        return n
    except BaseException:
        conn.rollback()
        raise


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo', required=True, type=Path)
    p.add_argument('--review', required=True, type=Path)
    p.add_argument('--apply', action='store_true', help='Explicitly apply after making a backup; default is dry run.')
    a = p.parse_args()
    repo = a.repo.resolve(strict=True)
    db = (repo / 'data_pipeline/database/tea_express_recommendation_v1.db').resolve(strict=True)
    initial_hash = sha256(db)
    rows = approved_rows(repo, a.review.resolve(strict=True))
    print('Approved structured fact candidates:', len(rows))
    print('Corrected scope:', js(CORRECTED_VALUE))
    print('Freshness remains unchecked; no source text or image copied.')
    with closing(sqlite3.connect(db.as_uri() + '?mode=ro', uri=True)) as src, closing(sqlite3.connect(':memory:')) as mem:
        check(src)
        src.backup(mem)
        print('=== IN-MEMORY DRY RUN ===')
        pending = transaction(mem, rows)
    if sha256(db) != initial_hash:
        raise RuntimeError('DB changed during dry run; rerun from a stable snapshot')
    print('Original DB SHA-256 unchanged during dry run: PASS')
    if not a.apply or not pending:
        print('No persistent changes.')
        return

    # Hold a reserved write lock while making the consistent backup. A separate
    # read-only connection backs up the committed state, before any inserts.
    with closing(sqlite3.connect(db.as_uri() + '?mode=rw', uri=True)) as target:
        target.execute('PRAGMA foreign_keys=ON')
        target.execute('BEGIN IMMEDIATE')
        try:
            if sha256(db) != initial_hash:
                raise RuntimeError('DB changed since dry run; stop before backup and apply')
            stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
            backup = db.with_name(f'{db.stem}_before_pilot_features_{stamp}.db')
            with backup.open('xb'):
                pass
            with closing(sqlite3.connect(db.as_uri() + '?mode=ro', uri=True)) as source, closing(sqlite3.connect(backup)) as dest:
                source.backup(dest)
                check(dest)
                if counts(dest) != counts(target):
                    raise RuntimeError('Backup counts differ from target')
            print('Backup verified:', backup)
            print('=== APPLY ===')
            before = counts(target)
            result = promote(target, rows)
            after = counts(target)
            n = result['inserted']
            if n != pending or any(after[t] - before[t] != n for t in TABLES):
                raise RuntimeError('Apply counts differ from dry run')
            check(target)
            second = promote(target, rows)
            if second['inserted'] or second['already_applied'] != len(rows) or counts(target) != after:
                raise RuntimeError('Apply duplicate-prevention failed')
            check(target)
            target.commit()
            for t in TABLES:
                print(f'{t}: {before[t]} -> {after[t]} (+{n})')
        except BaseException:
            target.rollback()
            raise
    with closing(sqlite3.connect(db.as_uri() + '?mode=ro', uri=True)) as final:
        check(final)
        print('Post-commit integrity / foreign keys: PASS')
    print('Apply complete; no API calls.')


if __name__ == '__main__':
    main()
