
from __future__ import annotations

import argparse
import re
import sqlite3
from datetime import datetime
from pathlib import Path


DB_PATH = Path(__file__).resolve().parent / (
    "tea_express_recommendation_v1.db"
)

TARGET_TABLES = (
    "tea_menu_items",
    "tea_house_details",
    "tea_experience_programs",
)

EXPECTED_CHECK_COUNTS = {
    "tea_menu_items": 2,
    "tea_house_details": 1,
    "tea_experience_programs": 2,
}


def quote_identifier(name):
    return '"' + name.replace('"', '""') + '"'


def get_columns(conn, table):
    return [
        row[1]
        for row in conn.execute(
            f"PRAGMA table_info({quote_identifier(table)})"
        )
    ]


def get_table_sql(conn, table):
    row = conn.execute(
        """
        SELECT sql
        FROM sqlite_master
        WHERE type = 'table' AND name = ?
        """,
        (table,),
    ).fetchone()

    if not row or not row[0]:
        raise RuntimeError(f"Table not found: {table}")

    return row[0]


def check_integrity(conn):
    integrity = conn.execute(
        "PRAGMA integrity_check"
    ).fetchall()

    foreign_keys = conn.execute(
        "PRAGMA foreign_key_check"
    ).fetchall()

    if integrity != [("ok",)]:
        raise RuntimeError(
            f"Integrity check failed: {integrity}"
        )

    if foreign_keys:
        raise RuntimeError(
            f"Foreign key violations: {foreign_keys}"
        )

    print("[PASS] Integrity check")
    print("[PASS] Foreign key check")


def create_backup():
    timestamp = datetime.now().strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    backup_dir = DB_PATH.parent / "backups"
    backup_dir.mkdir(exist_ok=True)

    backup_path = backup_dir / (
        f"{DB_PATH.stem}_before_currency_removal_"
        f"{timestamp}.db"
    )

    with sqlite3.connect(
        DB_PATH.as_uri() + "?mode=ro", uri=True
    ) as source:
        with sqlite3.connect(backup_path) as destination:
            source.backup(destination)
            check_integrity(destination)

    print(f"[BACKUP] {backup_path}")

    return backup_path


def split_table_definition(body):
    """Split top-level SQL definitions, not nested CHECKs."""

    parts = []
    start = 0
    depth = 0
    quote = None
    i = 0

    while i < len(body):
        char = body[i]

        if quote:
            if char == quote:
                if i + 1 < len(body) and body[i + 1] == quote:
                    i += 2
                    continue
                quote = None

        elif char in ("'", '"', "`"):
            quote = char

        elif char == "(":
            depth += 1

        elif char == ")":
            depth -= 1

        elif char == "," and depth == 0:
            parts.append(body[start:i].strip())
            start = i + 1

        i += 1

    if quote or depth != 0:
        raise RuntimeError("Unexpected SQL definition")

    parts.append(body[start:].strip())

    return parts


def build_new_table_sql(old_sql, table, temp_table):
    start = old_sql.index("(")
    end = old_sql.rindex(")")

    definitions = split_table_definition(
        old_sql[start + 1:end]
    )

    kept = []
    removed_columns = 0
    removed_checks = 0

    for definition in definitions:
        if re.match(
            r"^currency\s+TEXT\s*$",
            definition,
            flags=re.IGNORECASE,
        ):
            removed_columns += 1
            continue

        if (
            re.match(
                r"^CHECK\s*\(",
                definition,
                flags=re.IGNORECASE,
            )
            and re.search(
                r"\bcurrency\b",
                definition,
                flags=re.IGNORECASE,
            )
        ):
            removed_checks += 1
            continue

        if re.search(
            r"\bcurrency\b",
            definition,
            flags=re.IGNORECASE,
        ):
            raise RuntimeError(
                f"Unexpected currency dependency: {definition}"
            )

        kept.append(definition)

    if removed_columns != 1:
        raise RuntimeError(
            f"{table}: unexpected currency column count"
        )

    if removed_checks != EXPECTED_CHECK_COUNTS[table]:
        raise RuntimeError(
            f"{table}: unexpected currency CHECK count"
        )

    suffix = old_sql[end + 1:].strip().rstrip(";")

    new_sql = (
        f"CREATE TABLE {quote_identifier(temp_table)} (\n"
        + ",\n".join(kept)
        + "\n) "
        + suffix
    )

    return new_sql


def inspect_currency_values(conn, table):
    rows = conn.execute(
        f"""
        SELECT currency, COUNT(*)
        FROM {quote_identifier(table)}
        GROUP BY currency
        """
    ).fetchall()

    print(f"\n[{table}] Currency distribution: {rows}")

    for currency, count in rows:
        if currency is not None and currency != "KRW":
            raise RuntimeError(
                f"Unexpected currency: {currency} ({count} rows)"
            )


def inspect_currency_metadata(conn):
    """Inspect related metadata without modifying evidence."""

    tables = conn.execute(
        """
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
          AND name NOT LIKE 'sqlite_%'
        ORDER BY name
        """
    ).fetchall()

    print("\n=== Currency metadata inspection ===")

    for (table,) in tables:
        columns = get_columns(conn, table)
        table_name = quote_identifier(table)

        if "field_name" in columns:
            rows = conn.execute(
                f"""
                SELECT *
                FROM {table_name}
                WHERE field_name = ?
                """,
                ("currency",),
            ).fetchall()

            if rows:
                print(f"\n[FIELD STATE / EVIDENCE] {table}")
                print("Rows:", len(rows))

                for row in rows:
                    print(dict(zip(columns, row)))

        for column in columns:
            column_name = quote_identifier(column)

            rows = conn.execute(
                f"""
                SELECT *
                FROM {table_name}
                WHERE typeof({column_name}) = 'text'
                  AND CASE
                      WHEN json_valid({column_name})
                      THEN EXISTS (
                          SELECT 1
                          FROM json_tree({column_name})
                          WHERE key = 'currency'
                      )
                      ELSE 0
                  END
                """
            ).fetchall()

            if rows:
                print(f"\n[JSON EVIDENCE] {table}.{column}")
                print("Rows:", len(rows))

                for row in rows:
                    print(dict(zip(columns, row)))

    print("\n[INFO] Metadata and evidence are preserved.")


def snapshot_table(conn, table, columns):
    selected = ", ".join(
        quote_identifier(column)
        for column in columns
    )

    return conn.execute(
        f"""
        SELECT {selected}
        FROM {quote_identifier(table)}
        ORDER BY {selected}
        """
    ).fetchall()


def rebuild_table(conn, table):
    print(f"\n=== Migrating {table} ===")

    columns = get_columns(conn, table)

    if "currency" not in columns:
        raise RuntimeError(
            f"Currency column not found: {table}"
        )

    inspect_currency_values(conn, table)

    retained_columns = [
        column
        for column in columns
        if column != "currency"
    ]

    before = snapshot_table(
        conn, table, retained_columns
    )

    old_sql = get_table_sql(conn, table)

    old_foreign_keys = conn.execute(
        f"PRAGMA foreign_key_list({quote_identifier(table)})"
    ).fetchall()

    old_indexes = conn.execute(
        f"PRAGMA index_list({quote_identifier(table)})"
    ).fetchall()

    old_index_signatures = sorted(
        (row[1], row[2], row[3], row[4])
        for row in old_indexes
    )

    schema_objects = conn.execute(
        """
        SELECT type, name, sql
        FROM sqlite_master
        WHERE tbl_name = ?
          AND type IN ('index', 'trigger')
          AND sql IS NOT NULL
        ORDER BY type, name
        """,
        (table,),
    ).fetchall()

    for obj_type, name, sql in schema_objects:
        if re.search(r"\bcurrency\b", sql, re.IGNORECASE):
            raise RuntimeError(
                f"Unexpected dependency: {obj_type} {name}"
            )

    temp_table = f"__migration_new_{table}"

    new_sql = build_new_table_sql(
        old_sql, table, temp_table
    )

    selected = ", ".join(
        quote_identifier(column)
        for column in retained_columns
    )

    conn.execute(new_sql)

    conn.execute(
        f"""
        INSERT INTO {quote_identifier(temp_table)}
            ({selected})
        SELECT {selected}
        FROM {quote_identifier(table)}
        """
    )

    conn.execute(
        f"DROP TABLE {quote_identifier(table)}"
    )

    conn.execute(
        f"""
        ALTER TABLE {quote_identifier(temp_table)}
        RENAME TO {quote_identifier(table)}
        """
    )

    for _, _, sql in schema_objects:
        conn.execute(sql)

    after = snapshot_table(
        conn, table, retained_columns
    )

    if before != after:
        raise RuntimeError(
            f"Data preservation failed: {table}"
        )

    new_foreign_keys = conn.execute(
        f"PRAGMA foreign_key_list({quote_identifier(table)})"
    ).fetchall()

    if old_foreign_keys != new_foreign_keys:
        raise RuntimeError(
            f"Foreign keys changed: {table}"
        )

    new_indexes = conn.execute(
        f"PRAGMA index_list({quote_identifier(table)})"
    ).fetchall()

    new_index_signatures = sorted(
        (row[1], row[2], row[3], row[4])
        for row in new_indexes
    )

    if old_index_signatures != new_index_signatures:
        raise RuntimeError(
            f"Indexes changed: {table}"
        )

    if get_columns(conn, table) != retained_columns:
        raise RuntimeError(
            f"Unexpected column changes: {table}"
        )

    print(f"[PASS] Rows preserved: {len(before)}")
    print("[PASS] Foreign keys preserved")
    print("[PASS] Index signatures preserved")
    print("[PASS] Currency column removed")


def migrate(conn, apply=False):
    check_integrity(conn)

    currency_exists = [
        "currency" in get_columns(conn, table)
        for table in TARGET_TABLES
    ]

    if not any(currency_exists):
        print("[SKIP] Migration already applied.")
        return

    if not all(currency_exists):
        raise RuntimeError(
            "Partial migration detected. Aborting."
        )

    conn.execute("PRAGMA foreign_keys = OFF")
    conn.execute("BEGIN IMMEDIATE")

    try:
        inspect_currency_metadata(conn)

        for table in TARGET_TABLES:
            rebuild_table(conn, table)

        check_integrity(conn)

        if apply:
            conn.commit()
            print("\n[SUCCESS] Migration committed.")
        else:
            conn.rollback()
            print("\n[DRY RUN] All checks passed.")
            print("[DRY RUN] Changes rolled back.")

    except Exception:
        conn.rollback()
        print("\n[ROLLBACK] Migration failed.")
        raise

    finally:
        conn.execute("PRAGMA foreign_keys = ON")


def main():
    parser = argparse.ArgumentParser(
        description="Remove currency columns safely."
    )

    mode = parser.add_mutually_exclusive_group()

    mode.add_argument(
        "--dry-run",
        action="store_true",
        help="Test migration using an in-memory copy.",
    )

    mode.add_argument(
        "--apply",
        action="store_true",
        help="Back up and migrate the actual database.",
    )

    args = parser.parse_args()

    if not DB_PATH.is_file():
        raise FileNotFoundError(DB_PATH)

    print(f"Database: {DB_PATH}")
    print("SQLite version:", sqlite3.sqlite_version)

    if args.apply:
        print("Mode: APPLY")

        create_backup()

        with sqlite3.connect(
            DB_PATH, isolation_level=None
        ) as conn:
            migrate(conn, apply=True)

    else:
        print("Mode: DRY RUN")

        with sqlite3.connect(
            DB_PATH.as_uri() + "?mode=ro",
            uri=True,
        ) as source:
            with sqlite3.connect(
                ":memory:",
                isolation_level=None,
            ) as conn:
                source.backup(conn)
                migrate(conn, apply=False)

        print("[PASS] Original database was not modified.")


if __name__ == "__main__":
    main()
