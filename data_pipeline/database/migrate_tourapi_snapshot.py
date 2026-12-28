import os
import sqlite3
import tempfile

from pathlib import Path
from contextlib import closing


ROOT = Path(__file__).resolve().parents[1]

SOURCE_DB = (
    ROOT / "database"
    / "tea_express_visitseoul_completed.db"
)

TARGET_DB = (
    ROOT / "database"
    / "tea_express_tourapi_enriched.db"
)

TABLES = [
    "tea_houses",
    "place_sources",
    "collection_logs",
    "tea_house_details",
    "detail_evidence",
]


def get_counts(conn):

    return {
        table: conn.execute(
            f'SELECT COUNT(*) FROM "{table}"'
        ).fetchone()[0]
        for table in TABLES
    }


def rebuild_table(conn, table):

    ddl = conn.execute(
        """
        SELECT sql
        FROM sqlite_master
        WHERE type = 'table' AND name = ?
        """,
        (table,)
    ).fetchone()[0]

    if "'tourapi'" in ddl:
        raise RuntimeError(f"{table} already migrated")

    if ddl.count("'visitseoul'") != 1:
        raise RuntimeError(
            f"Unexpected schema in {table}"
        )

    dependent_objects = conn.execute(
        """
        SELECT sql
        FROM sqlite_master
        WHERE tbl_name = ?
          AND type IN ('index', 'trigger')
          AND sql IS NOT NULL
        """,
        (table,)
    ).fetchall()

    new_table = f"_migration_{table}"

    definition = ddl[ddl.index("("):]

    definition = definition.replace(
        "'visitseoul'",
        "'visitseoul', 'tourapi'",
        1
    )

    conn.execute(
        f'CREATE TABLE "{new_table}" {definition}'
    )

    columns = [
        row[1]
        for row in conn.execute(
            f'PRAGMA table_info("{table}")'
        )
    ]

    column_list = ", ".join(
        f'"{column}"' for column in columns
    )

    conn.execute(f"""
        INSERT INTO "{new_table}" ({column_list})
        SELECT {column_list}
        FROM "{table}"
    """)

    conn.execute(f'DROP TABLE "{table}"')

    conn.execute(
        f'ALTER TABLE "{new_table}" RENAME TO "{table}"'
    )

    for (sql,) in dependent_objects:
        conn.execute(sql)

    print(f"Migrated table: {table}")


def main():

    if TARGET_DB.exists():
        raise SystemExit("ERROR: Target DB already exists")

    source_uri = (
        SOURCE_DB.resolve(strict=True).as_uri()
        + "?mode=ro"
    )

    fd, temp_name = tempfile.mkstemp(
        suffix=".db",
        dir=TARGET_DB.parent
    )

    os.close(fd)

    temp_path = Path(temp_name)

    try:

        with closing(
            sqlite3.connect(source_uri, uri=True)
        ) as source:

            with closing(
                sqlite3.connect(temp_path)
            ) as destination:

                source.backup(destination)

                before = get_counts(destination)

                print("SCHEMA MIGRATION")
                print("=" * 60)
                print("Before:", before)

                destination.execute(
                    "PRAGMA foreign_keys = OFF"
                )

                destination.execute("BEGIN IMMEDIATE")

                try:

                    rebuild_table(
                        destination,
                        "place_sources"
                    )

                    rebuild_table(
                        destination,
                        "detail_evidence"
                    )

                    after = get_counts(destination)

                    if before != after:
                        raise RuntimeError(
                            "Record counts changed"
                        )

                    violations = destination.execute(
                        "PRAGMA foreign_key_check"
                    ).fetchall()

                    if violations:
                        raise RuntimeError(
                            "Foreign key violations detected"
                        )

                    integrity = destination.execute(
                        "PRAGMA integrity_check"
                    ).fetchall()

                    if integrity != [("ok",)]:
                        raise RuntimeError(
                            "Integrity check failed"
                        )

                    destination.commit()

                except Exception:

                    destination.rollback()
                    raise

                destination.execute(
                    "PRAGMA foreign_keys = ON"
                )

                print("After:", after)
                print("Integrity check: ok")
                print("Foreign key violations: 0")

                for table in [
                    "place_sources",
                    "detail_evidence"
                ]:

                    ddl = destination.execute(
                        """
                        SELECT sql
                        FROM sqlite_master
                        WHERE name = ?
                        """,
                        (table,)
                    ).fetchone()[0]

                    print(
                        table,
                        "| TourAPI literal present:",
                        "'tourapi'" in ddl
                    )

        if TARGET_DB.exists():
            raise FileExistsError(TARGET_DB)

        temp_path.rename(TARGET_DB)

    finally:

        if temp_path.exists():
            temp_path.unlink()

    print("=" * 60)
    print("New snapshot:", TARGET_DB)
    print("Original database modified: NO")
    print("API requests: 0")
    print("New store records inserted: 0")


if __name__ == "__main__":
    main()