"""Create a new recommendation snapshot; never modify the original SQLite DB."""
from pathlib import Path
from data_pipeline.tests.test_database import conn
from migrate_remove_currency import rebuild_table, get_columns
import shutil
import sqlite3
import tempfile

NEW_TABLES = (
    "tea_menu_items",
    "tea_experience_programs",
    "tea_house_attributes",
    "recommendation_field_states",
    "recommendation_evidence",
)
REQUIRED_TABLES = (
    "tea_houses", "place_sources", "tea_house_details", "collection_logs",
    "detail_evidence", "enrichment_candidates",
)


def quote_identifier(name):
    return '"' + name.replace('"', '""') + '"'


def check_integrity(conn):
    integrity = conn.execute("PRAGMA integrity_check").fetchall()
    violations = conn.execute("PRAGMA foreign_key_check").fetchall()
    if integrity != [("ok",)] or violations:
        raise RuntimeError(f"Integrity: {integrity}; FK violations: {violations}")


def existing_objects(conn):
    return {
        (kind, name): ddl
        for kind, name, ddl in conn.execute(
            "SELECT type, name, sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'"
        )
    }


def counts(conn, objects):
    return {
        name: conn.execute(
            f"SELECT COUNT(*) FROM {quote_identifier(name)}"
        ).fetchone()[0]
        for kind, name in objects
        if kind in ("table", "view")
    }

def normalize_recommendation_schema(conn):
    """Normalize inherited price fields to KRW-only schema."""

    table = "tea_house_details"

    if "currency" not in get_columns(conn, table):
        print("[SKIP] Detail currency column already absent.")
        return

    if conn.in_transaction:
        raise RuntimeError(
            "Schema normalization requires a separate transaction."
        )

    conn.execute("PRAGMA foreign_keys = OFF")
    conn.execute("BEGIN IMMEDIATE")

    try:
        rebuild_table(conn, table)
        check_integrity(conn)

        conn.commit()

        print("[PASS] Recommendation schema normalized.")

    except BaseException:
        conn.rollback()
        raise

    finally:
        conn.execute("PRAGMA foreign_keys = ON")


def migrate(source, target, schema_file):
    source, target, schema_file = map(Path, (source, target, schema_file))
    source, target = source.resolve(), target.resolve()
    if not source.is_file():
        raise FileNotFoundError(source)
    if target.exists() or source == target:
        raise FileExistsError(f"Refusing to overwrite: {target}")
    ddl = schema_file.read_text(encoding="utf-8-sig")

    fd, work_name = tempfile.mkstemp(suffix=".db", dir=target.parent)
    import os
    os.close(fd)
    work = Path(work_name)
    created_target = False

    try:
        # SQLite backup captures a consistent snapshot, including committed WAL data.
        src = sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)
        dst = sqlite3.connect(work)
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()

        conn = sqlite3.connect(work)
        try:
            conn.execute("PRAGMA foreign_keys = ON")
            check_integrity(conn)
            before = existing_objects(conn)
            missing = [n for n in REQUIRED_TABLES if ("table", n) not in before]
            if missing or ("view", "offline_field_observations") not in before:
                raise RuntimeError(f"Unexpected source schema. Missing tables: {missing}")
            if any(("table", n) in before for n in NEW_TABLES):
                raise RuntimeError("Recommendation extension already present in source.")
            before_counts = counts(conn, before)

            conn.executescript(ddl)
            check_integrity(conn)

            after = existing_objects(conn)
            if any(after.get(key) != value for key, value in before.items()):
                raise RuntimeError("A legacy schema object was changed.")
            if counts(conn, before) != before_counts:
                raise RuntimeError("Legacy table/view counts changed.")
            new_counts = counts(conn, [("table", n) for n in NEW_TABLES])
            if any(new_counts.values()):
                raise RuntimeError("Unexpected rows in new tables.")

            conn.commit()

            # Normalize only the temporary recommendation snapshot.
            normalize_recommendation_schema(conn)

            # Validate the final recommendation schema.
            for table in (
                "tea_menu_items",
                "tea_house_details",
                "tea_experience_programs",
            ):
                if "currency" in get_columns(conn, table):
                    raise RuntimeError(
                        f"Unexpected currency column: {table}"
                    )

            check_integrity(conn)

            normalized_objects = existing_objects(conn)

            for key, value in before.items():
                if key == ("table", "tea_house_details"):
                    continue

                if normalized_objects.get(key) != value:
                    raise RuntimeError(
                        f"Unexpected legacy schema change: {key}"
                    )

            if counts(conn, before) != before_counts:
                raise RuntimeError(
                    "Legacy counts changed during normalization."
                )
        finally:
            conn.close()

        # Exclusive creation; no existing destination can be overwritten.
        with target.open("xb") as out:
            created_target = True
            with work.open("rb") as inp:
                shutil.copyfileobj(inp, out)
        # Open the delivered file independently to verify the copy is usable.
        verified = sqlite3.connect(target.as_uri() + "?mode=ro", uri=True)
        try:
            check_integrity(verified)
            if counts(verified, before) != before_counts:
                raise RuntimeError("Legacy counts changed in delivered snapshot.")
            if counts(verified, [("table", n) for n in NEW_TABLES]) != new_counts:
                raise RuntimeError("New table counts changed in delivered snapshot.")
        finally:
            verified.close()

        print(f"Source (read-only): {source}")
        print(f"New snapshot: {target}")
        print("\n=== Legacy counts preserved ===")
        for name, count in sorted(before_counts.items()):
            print(f"{name}: {count}")
        print("\n=== New tables ===")
        for name, count in new_counts.items():
            print(f"{name}: {count}")
        print("\nIntegrity: ok")
        print("Foreign key violations: 0")
        print("Migration complete. No enrichment or backfill performed.")
    except BaseException:
        if created_target:
            target.unlink(missing_ok=True)
        raise
    finally:
        work.unlink(missing_ok=True)


if __name__ == "__main__":
    pipeline = Path(__file__).resolve().parents[1]
    migrate(
        pipeline / "database" / "tea_express_offline_ready.db",
        pipeline / "database" / "tea_express_recommendation_v1.db",
        pipeline / "schema" / "recommendation_extension_v1.sql",
    )
