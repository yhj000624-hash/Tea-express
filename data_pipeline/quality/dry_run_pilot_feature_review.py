"""Simulate a reviewed-feature import on an in-memory copy; never write the DB.

Pending candidates are simulated only to test relational compatibility. They
are NOT approved for promotion. This script deliberately has no apply mode.
Place beside build_pilot_feature_review.py in data_pipeline/quality.
"""

import argparse
import csv
import hashlib
import json
import sqlite3
from collections import Counter
from pathlib import Path

from build_pilot_feature_review import build


TABLES = ('tea_house_attributes', 'recommendation_field_states', 'recommendation_evidence')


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


def normalized_csv_row(row):
    return {k: '' if v is None else str(v) for k, v in row.items()}


def load_and_validate(repo, review):
    with review.open(encoding='utf-8-sig', newline='') as stream:
        rows = list(csv.DictReader(stream))
    expected = [normalized_csv_row(row) for row in build(repo)]
    if rows != expected:
        raise RuntimeError('CSV does not match the freshly reconstructed candidate queue; regenerate or inspect the differences.')
    if not rows or any(r['comparison_status'] != 'new_candidate' for r in rows):
        raise RuntimeError('Expected only new candidates; resolve existing values first.')
    return rows


def simulate(conn, rows):
    result = Counter()
    for row in rows:
        sid = int(row['tea_house_id'])
        key = (sid, row['attribute_name'], row['scope_key'])
        value = row['attribute_value_json']
        ref = json.dumps({k: row[k] for k in (
            'source_file', 'source_record_id', 'content_id', 'content_type_id',
            'store_index', 'observation_index', 'record_index', 'endpoint', 'raw_field',
            'overview_sha256', 'source_modified_at_raw', 'copyright_code',
            'raw_identity_status', 'review_status', 'usage_status')}, ensure_ascii=False, sort_keys=True)
        existing = conn.execute('''SELECT attribute_id, attribute_value_json FROM tea_house_attributes
            WHERE tea_house_id=? AND attribute_name=? AND scope_key=?''', key).fetchone()
        if existing is None:
            aid = conn.execute('''INSERT INTO tea_house_attributes
                (tea_house_id, attribute_name, scope_key, attribute_value_json)
                VALUES (?, ?, ?, ?)''', (*key, value)).lastrowid
            result['inserted_attribute'] += 1
        else:
            aid, prior = existing
            if prior is None or json.loads(prior) != json.loads(value):
                raise RuntimeError(f'Attribute conflict: {key}')
            result['existing_attribute'] += 1

        state = conn.execute('''SELECT field_state_id FROM recommendation_field_states
            WHERE tea_house_id=? AND attribute_id=? AND field_name='attribute_value_json' ''', (sid, aid)).fetchone()
        if state is None:
            fsid = conn.execute('''INSERT INTO recommendation_field_states
                (tea_house_id, attribute_id, field_name, collection_status, verification_status,
                 conflict_status, freshness_status, applicability_status)
                VALUES (?, ?, 'attribute_value_json', 'collected', 'unverified', 'unchecked', 'unchecked', 'unknown')''', (sid, aid)).lastrowid
            result['inserted_state'] += 1
        else:
            fsid = state[0]
            result['existing_state'] += 1

        found = conn.execute('''SELECT 1 FROM recommendation_evidence
            WHERE field_state_id=? AND observed_value_json=? AND source_type=? AND reference_note=?''',
            (fsid, value, row['provider'], ref)).fetchone()
        if found is None:
            conn.execute('''INSERT INTO recommendation_evidence
                (field_state_id, observed_value_json, source_type, source_url, reference_note,
                 collected_at, source_verification_status, branch_match_status, quote_verification_status)
                VALUES (?, ?, ?, ?, ?, ?, 'unverified', 'unchecked', 'not_applicable')''',
                (fsid, value, row['provider'], row['source_url'] or None, ref, row['collected_at'] or None))
            result['inserted_evidence'] += 1
        else:
            result['existing_evidence'] += 1
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True, type=Path)
    parser.add_argument('--review', required=True, type=Path)
    args = parser.parse_args()
    repo = args.repo.resolve(strict=True)
    db = (repo / 'data_pipeline/database/tea_express_recommendation_v1.db').resolve(strict=True)
    before_hash = sha256(db)
    rows = load_and_validate(repo, args.review.resolve(strict=True))
    print('CSV/source reconstruction: PASS')
    for field in ('copyright_code', 'raw_identity_status', 'review_status', 'usage_status'):
        print(f'{field}: {dict(Counter(r[field] for r in rows))}')
    print('Promotion approved: 0 (simulation only)')

    with sqlite3.connect(db.as_uri() + '?mode=ro', uri=True) as original, sqlite3.connect(':memory:') as mem:
        check(original)
        original.backup(mem)
        mem.execute('PRAGMA foreign_keys=ON')
        before = counts(mem)
        mem.execute('BEGIN')
        first = simulate(mem, rows)
        check(mem)
        after = counts(mem)
        expected = {t: len(rows) for t in TABLES}
        delta = {t: after[t] - before[t] for t in TABLES}
        if delta != expected:
            raise RuntimeError(f'Unexpected first-pass counts: {delta}')
        second = simulate(mem, rows)
        if counts(mem) != after or any(second.get(f'inserted_{t}', 0) for t in ('attribute', 'state', 'evidence')):
            raise RuntimeError('Second-pass duplicate test failed')
        check(mem)
        print('First-pass simulation:', dict(first))
        print('Second-pass simulation:', dict(second))
        for t in TABLES:
            print(f'{t}: {before[t]} -> {after[t]} (+{delta[t]})')
        mem.rollback()
        if counts(mem) != before:
            raise RuntimeError('Rollback failed')
        print('Rollback and duplicate-prevention: PASS')
        print('Integrity / foreign keys: PASS')
    if sha256(db) != before_hash:
        raise RuntimeError('Database file hash changed during simulation')
    print('Original DB SHA-256 unchanged: PASS')
    print('No API calls, no persistent changes, no promotion approval.')


if __name__ == '__main__':
    main()
