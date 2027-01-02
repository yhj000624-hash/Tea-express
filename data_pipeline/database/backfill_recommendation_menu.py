"""Conservatively backfill legacy canonical menu labels and evidence links.

Default: dry-run on an in-memory backup (source snapshot opened read-only).
--apply: transactionally insert into tea_express_recommendation_v1.db only.
No web calls, no automatic price/type inference, no legacy table changes.
"""
from argparse import ArgumentParser
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import sqlite3
import unicodedata


def normalise_label(value):
    return unicodedata.normalize("NFC", value.strip())


def canonical_labels(raw):
    """The audited canonical menu format is a JSON array of strings."""
    value = json.loads(raw)
    if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
        raise ValueError(f"Unexpected canonical menu structure: {raw!r}")
    return list(dict.fromkeys(normalise_label(x) for x in value if x.strip()))


def evidence_labels(raw):
    """Extract exact labels from the observed legacy formats, never substring-match."""
    try:
        value = json.loads(raw)
    except (ValueError, TypeError):
        value = raw
    if isinstance(value, dict):
        entries = [value]
    elif isinstance(value, list):
        entries = value
    elif isinstance(value, str):
        entries = re.split(r"\s+/\s+|,\s*", value)
    else:
        entries = []
    matches = {}
    for entry in entries:
        data = entry if isinstance(entry, dict) else {}
        label = data.get("name") if isinstance(entry, dict) else entry
        if not isinstance(label, str):
            continue
        label = normalise_label(re.sub(r"\s+등\s*$", "", label))
        if label:
            matches[label] = data
    return matches


def check_db(conn):
    if conn.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise RuntimeError("SQLite integrity check failed")
    if conn.execute("PRAGMA foreign_key_check").fetchall():
        raise RuntimeError("Foreign key violations found")


def ensure_item(conn, venue_id, name, stats):
    rows = conn.execute(
        """SELECT menu_item_id FROM tea_menu_items
           WHERE tea_house_id = ? AND item_name = ?""",
        (venue_id, name),
    ).fetchall()
    if len(rows) > 1:
        raise RuntimeError(f"Ambiguous existing item: {venue_id}, {name!r}")
    if rows:
        stats["existing_items_reused"] += 1
        return rows[0][0]
    item_id = conn.execute(
        "INSERT INTO tea_menu_items(tea_house_id, item_name) VALUES(?, ?)",
        (venue_id, name),
    ).lastrowid
    stats["new_items_inserted"] += 1
    return item_id


def ensure_state(conn, venue_id, item_id, field, stats):
    row = conn.execute(
        """SELECT field_state_id FROM recommendation_field_states
           WHERE tea_house_id = ? AND menu_item_id = ? AND field_name = ?
             AND program_id IS NULL AND attribute_id IS NULL""",
        (venue_id, item_id, field),
    ).fetchone()
    if row:
        stats["existing_states_reused"] += 1
        return row[0]
    state_id = conn.execute(
        """INSERT INTO recommendation_field_states
           (tea_house_id, menu_item_id, field_name, collection_status)
           VALUES(?, ?, ?, 'collected')""",
        (venue_id, item_id, field),
    ).lastrowid
    stats["new_field_states"] += 1
    return state_id


def link_evidence(conn, state_id, legacy_id, source_type, value, stats):
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True)
    found = conn.execute(
        """SELECT 1 FROM recommendation_evidence
           WHERE field_state_id = ? AND legacy_evidence_id = ?
             AND observed_value_json = ?""",
        (state_id, legacy_id, payload),
    ).fetchone()
    if found:
        stats["existing_evidence_links"] += 1
        return
    conn.execute(
        """INSERT INTO recommendation_evidence
           (field_state_id, observed_value_json, source_type,
            reference_note, legacy_evidence_id)
           VALUES (?, ?, ?, ?, ?)""",
        (
            state_id, payload, source_type,
            "Conservative extraction from a matching legacy menu observation; "
            "no independent source or currentness verification performed.",
            legacy_id,
        ),
    )
    stats["new_evidence_links"] += 1


def explicit_price(data):
    """Extract an explicitly observed KRW price."""

    price = data.get("price")
    currency = data.get("currency")

    if (
        isinstance(price, int)
        and not isinstance(price, bool)
        and price >= 0
        and currency == "KRW"
    ):
        return price

    return None

def backfill(conn):
    stats = Counter()
    legacy_menu = conn.execute(
        "SELECT tea_house_id, menu FROM tea_house_details WHERE menu IS NOT NULL ORDER BY tea_house_id"
    ).fetchall()

    by_venue = defaultdict(list)
    for evidence_id, venue_id, value, source_type in conn.execute(
        """SELECT evidence_id, tea_house_id, observed_value, source_type
           FROM detail_evidence WHERE field_name = 'menu' ORDER BY evidence_id"""
    ):
        by_venue[venue_id].append((evidence_id, source_type, evidence_labels(value)))

    stats["legacy_menu_rows"] = len(legacy_menu)
    stats["legacy_menu_evidence_rows"] = sum(len(v) for v in by_venue.values())
    matched_evidence_ids = set()
    for venue_id, raw in legacy_menu:
        labels = canonical_labels(raw)
        for label in labels:
            stats["canonical_menu_labels"] += 1
            item_id = ensure_item(conn, venue_id, label, stats)
            name_state = ensure_state(conn, venue_id, item_id, "item_name", stats)
            matched = False
            for evidence_id, source_type, entries in by_venue[venue_id]:
                if label not in entries:
                    continue
                matched = True
                matched_evidence_ids.add(evidence_id)
                link_evidence(conn, name_state, evidence_id, source_type, label, stats)
                if (price := explicit_price(entries[label])) is not None:
                    # Preserve historical KRW price evidence without promoting
                    # it to the canonical menu price.
                    # Original currency information remains in legacy evidence.

                    state_id = ensure_state(
                        conn,
                        venue_id,
                        item_id,
                        "price",
                        stats,
                    )

                    link_evidence(
                        conn,
                        state_id,
                        evidence_id,
                        source_type,
                        price,
                        stats,
                    )

                    stats["explicit_price_observations"] += 1
            if matched:
                stats["labels_with_matching_evidence"] += 1
            else:
                stats["labels_without_matching_evidence"] += 1
                print(f"UNMATCHED MENU LABEL: tea_house_id={venue_id}, item={label!r}")

    stats["legacy_menu_evidence_matched"] = len(matched_evidence_ids)
    stats["legacy_menu_evidence_unmatched"] = (
        stats["legacy_menu_evidence_rows"] - len(matched_evidence_ids)
    )
    return stats


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Commit changes to the new snapshot")
    args = parser.parse_args()

    db_path = Path(__file__).resolve().parent / "tea_express_recommendation_v1.db"
    if not db_path.is_file():
        raise FileNotFoundError(db_path)
    if args.apply:
        conn = sqlite3.connect(db_path.resolve().as_uri() + "?mode=rw", uri=True)
    else:
        src = sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True)
        conn = sqlite3.connect(":memory:")
        try:
            src.backup(conn)
        finally:
            src.close()

    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("BEGIN IMMEDIATE")
        check_db(conn)
        legacy_before = {
            name: conn.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
            for name in (
                "tea_houses", "place_sources", "tea_house_details", "collection_logs",
                "detail_evidence", "enrichment_candidates", "offline_field_observations",
            )
        }
        stats = backfill(conn)
        check_db(conn)
        for name, previous_count in legacy_before.items():
            current_count = conn.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
            if current_count != previous_count:
                raise RuntimeError(f"Legacy count changed for {name}")

        print("=== Menu Backfill ===")
        for key in (
            "legacy_menu_rows", "legacy_menu_evidence_rows", "canonical_menu_labels",
            "new_items_inserted", "existing_items_reused",
            "labels_with_matching_evidence", "labels_without_matching_evidence",
            "legacy_menu_evidence_matched", "legacy_menu_evidence_unmatched",
            "new_field_states", "existing_states_reused", "new_evidence_links",
            "existing_evidence_links", "explicit_price_observations",
        ):
            print(f"{key}: {stats[key]}")
        print("\n=== Resulting table counts ===")
        for name in (
            "tea_menu_items", "tea_experience_programs", "tea_house_attributes",
            "recommendation_field_states", "recommendation_evidence",
        ):
            count = conn.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
            print(f"{name}: {count}")
        print("Canonical menu prices present:", conn.execute(
            "SELECT COUNT(*) FROM tea_menu_items WHERE price IS NOT NULL"
        ).fetchone()[0])
        print("Integrity: ok")
        print("Foreign key violations: 0")

        if args.apply:
            conn.commit()
            print("APPLIED: New recommendation snapshot updated.")
        else:
            conn.rollback()
            print("DRY RUN: Original snapshot unchanged. Use --apply to commit.")
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    main()
