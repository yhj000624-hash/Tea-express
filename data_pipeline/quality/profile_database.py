
"""Read-only data profiling for the Tea-Express database."""

import argparse
import sqlite3
import sys

from datetime import datetime, timezone
from pathlib import Path


DEFAULT_DB_PATH = (
    Path(__file__).resolve().parents[1]
    / "database"
    / "tea_express_visitseoul_completed.db"
)

UNKNOWN_VALUES = (
    "unknown",
    "n/a",
    "not available",
    "not verified",
    "unverified",
    "미확인",
    "알 수 없음",
)

DETAIL_FIELDS = (
    "opening_hours",
    "closed_days",
    "menu",
    "price_min",
    "price_max",
    "currency",
    "reservation_available",
    "parking_available",
    "english_menu",
    "english_speaking_staff",
    "english_tea_experience",
    "english_website",
)

VERIFIED_CATEGORIES = (
    "tea_house",
    "traditional_tea_house",
    "tea_experience_venue",
)


def quote_identifier(name):
    """Safely quote a SQLite table or column identifier."""
    return '"' + name.replace('"', '""') + '"'


def percentage(count, total):
    """Calculate a percentage without division by zero."""
    return 100 * count / total if total else None


def format_percentage(value):
    return f"{value:.2f}%" if value is not None else "N/A"


def print_section(title):
    print("\n" + "=" * 90)
    print(title)
    print("=" * 90)


def connect_read_only(db_path):
    """Open an existing database without write permission."""
    db_path = Path(db_path).resolve()

    if not db_path.is_file():
        raise FileNotFoundError(
            f"Database not found: {db_path}"
        )

    connection = sqlite3.connect(
        db_path.as_uri() + "?mode=ro",
        uri=True,
    )

    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA query_only = ON")

    return connection


def get_tables(connection):
    rows = connection.execute(
        """
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
          AND name NOT LIKE 'sqlite_%'
        ORDER BY name
        """
    ).fetchall()

    return [row["name"] for row in rows]


def get_schema(connection, table):
    return connection.execute(
        f"PRAGMA table_info({quote_identifier(table)})"
    ).fetchall()


def get_columns(connection, table):
    return {
        row["name"]
        for row in get_schema(connection, table)
    }


def count_records(connection, table):
    return connection.execute(
        f"SELECT COUNT(*) FROM {quote_identifier(table)}"
    ).fetchone()[0]


def find_column(connection, table, candidates):
    columns = get_columns(connection, table)

    for candidate in candidates:
        if candidate in columns:
            return candidate

    return None


def missing_conditions(column):
    """Return mutually exclusive missing-value conditions."""
    col = quote_identifier(column)
    normalized = f"LOWER(TRIM(CAST({col} AS TEXT)))"

    placeholders = ", ".join(
        "?" for _ in UNKNOWN_VALUES
    )

    null_condition = f"{col} IS NULL"

    blank_condition = (
        f"{col} IS NOT NULL "
        f"AND TRIM(CAST({col} AS TEXT)) = ''"
    )

    unknown_condition = (
        f"{col} IS NOT NULL "
        f"AND {normalized} IN ({placeholders})"
    )

    return (
        null_condition,
        blank_condition,
        unknown_condition,
    )


def profile_column(connection, table, column):
    null_cond, blank_cond, unknown_cond = (
        missing_conditions(column)
    )

    row = connection.execute(
        f"""
        SELECT
            COUNT(*) AS total,
            COUNT(CASE WHEN {null_cond}
                       THEN 1 END) AS null_count,
            COUNT(CASE WHEN {blank_cond}
                       THEN 1 END) AS blank_count,
            COUNT(CASE WHEN {unknown_cond}
                       THEN 1 END) AS unknown_count
        FROM {quote_identifier(table)}
        """,
        UNKNOWN_VALUES,
    ).fetchone()

    total = row["total"]

    missing = (
        row["null_count"]
        + row["blank_count"]
        + row["unknown_count"]
    )

    return {
        "total": total,
        "null": row["null_count"],
        "blank": row["blank_count"],
        "unknown": row["unknown_count"],
        "missing": missing,
        "present": total - missing,
        "missing_rate": percentage(missing, total),
        "completeness": percentage(
            total - missing, total
        ),
    }


def check_integrity(connection):
    print_section("1. DATABASE INTEGRITY")

    results = connection.execute(
        "PRAGMA integrity_check"
    ).fetchall()

    for row in results:
        print(f"Integrity check: {row[0]}")

    violations = connection.execute(
        "PRAGMA foreign_key_check"
    ).fetchall()

    print(f"Foreign key violations: {len(violations)}")

    for row in violations[:20]:
        print(tuple(row))

    query_only = connection.execute(
        "PRAGMA query_only"
    ).fetchone()[0]

    print(f"Query-only mode: {bool(query_only)}")


def profile_schema(connection, tables):
    print_section("2. DATABASE SCHEMA")

    for table in tables:
        print(f"\nTable: {table}")
        print(f"Records: {count_records(connection, table)}")

        for column in get_schema(connection, table):
            print(
                f"  {column['name']:<30} "
                f"{column['type']:<12} "
                f"NOT NULL={bool(column['notnull'])!s:<5} "
                f"PK={column['pk']} "
                f"DEFAULT={column['dflt_value']}"
            )


def profile_missing_values(connection, tables):
    print_section("3. FIELD-LEVEL MISSING VALUES")

    for table in tables:
        print(f"\nTable: {table}")

        print(
            f"{'Column':<32}"
            f"{'NULL':>7}"
            f"{'Blank':>7}"
            f"{'Unknown':>9}"
            f"{'Missing %':>12}"
            f"{'Complete %':>13}"
        )

        print("-" * 80)

        required = []
        optional = []

        for column in get_schema(connection, table):
            name = column["name"]
            stats = profile_column(
                connection, table, name
            )

            print(
                f"{name:<32}"
                f"{stats['null']:>7}"
                f"{stats['blank']:>7}"
                f"{stats['unknown']:>9}"
                f"{format_percentage(stats['missing_rate']):>12}"
                f"{format_percentage(stats['completeness']):>13}"
            )

            if column["notnull"] or column["pk"]:
                required.append(stats)
            else:
                optional.append(stats)

        for label, group in (
            ("Schema-required fields", required),
            ("Schema-optional fields", optional),
        ):
            total_cells = sum(
                item["total"] for item in group
            )
            present_cells = sum(
                item["present"] for item in group
            )

            print(
                f"{label} completeness: "
                f"{format_percentage(percentage(present_cells, total_cells))}"
            )


def print_distribution(connection, table, column):
    col = quote_identifier(column)

    rows = connection.execute(
        f"""
        SELECT {col} AS value, COUNT(*) AS count
        FROM {quote_identifier(table)}
        GROUP BY {col}
        ORDER BY count DESC
        """
    ).fetchall()

    total = count_records(connection, table)

    print(f"\n{table}.{column}")

    for row in rows:
        value = row["value"]

        if value is None:
            value = "<NULL>"
        elif isinstance(value, str) and not value.strip():
            value = "<BLANK>"

        print(
            f"  {str(value):<40}"
            f"{row['count']:>6} "
            f"({format_percentage(percentage(row['count'], total))})"
        )


def profile_categories(connection, tables):
    print_section("4. CATEGORY AND STATUS DISTRIBUTION")

    if "tea_houses" not in tables:
        print("Skipped: tea_houses not found.")
        return

    table = "tea_houses"

    category = find_column(
        connection,
        table,
        (
            "category",
            "tea_category",
            "venue_category",
            "venue_type",
        ),
    )

    if category:
        print_distribution(connection, table, category)

        placeholders = ", ".join(
            "?" for _ in VERIFIED_CATEGORIES
        )

        verified_category_count = connection.execute(
            f"""
            SELECT COUNT(*)
            FROM {quote_identifier(table)}
            WHERE LOWER(TRIM({quote_identifier(category)}))
                  IN ({placeholders})
            """,
            VERIFIED_CATEGORIES,
        ).fetchone()[0]

        total = count_records(connection, table)

        print(
            "\nRecognized tea-category records: "
            f"{verified_category_count}/{total}"
        )

        print(
            "Other or unclassified records: "
            f"{total - verified_category_count}"
        )

        print(
            "Note: Category assignment alone does not "
            "prove evidence-based verification."
        )
    else:
        print("Category column not detected.")

    for column in (
        "verification_status",
        "classification_status",
        "review_status",
        "open_status",
        "business_status",
    ):
        if column in get_columns(connection, table):
            print_distribution(
                connection, table, column
            )


def profile_regions(connection, tables):
    print_section("5. GEOGRAPHIC DISTRIBUTION")

    if "tea_houses" not in tables:
        print("Skipped: tea_houses not found.")
        return

    table = "tea_houses"

    region = find_column(
        connection,
        table,
        (
            "district",
            "district_name",
            "gu",
            "sigungu",
            "region",
            "search_region",
        ),
    )

    if region:
        print_distribution(connection, table, region)
        print(
            "Note: Confirm whether this field represents "
            "a district or a search region."
        )
        return

    address = find_column(
        connection,
        table,
        (
            "road_addr",
            "road_address",
            "address",
            "jibun_addr",
            "jibun_address",
        ),
    )

    if not address:
        print("No recognized region or address column.")
        return

    districts = (
        "종로구", "중구", "용산구", "성동구", "광진구",
        "동대문구", "중랑구", "성북구", "강북구", "도봉구",
        "노원구", "은평구", "서대문구", "마포구", "양천구",
        "강서구", "구로구", "금천구", "영등포구", "동작구",
        "관악구", "서초구", "강남구", "송파구", "강동구",
    )

    counts = {district: 0 for district in districts}
    counts["unknown"] = 0

    rows = connection.execute(
        f"""
        SELECT {quote_identifier(address)}
        FROM {quote_identifier(table)}
        """
    ).fetchall()

    for row in rows:
        tokens = str(row[0] or "").split()

        matches = [
            district for district in districts
            if district in tokens
        ]

        if len(matches) == 1:
            counts[matches[0]] += 1
        else:
            counts["unknown"] += 1

    print(f"District inferred from address: {address}")

    for district, count in sorted(
        counts.items(),
        key=lambda item: (-item[1], item[0]),
    ):
        print(
            f"  {district:<12} {count:>5} "
            f"({format_percentage(percentage(count, len(rows)))})"
        )


def find_parent_relationship(connection, child_table):
    """Detect a single-column FK to tea_houses."""
    rows = connection.execute(
        f"""
        PRAGMA foreign_key_list(
            {quote_identifier(child_table)}
        )
        """
    ).fetchall()

    candidates = [
        row for row in rows
        if row["table"] == "tea_houses"
    ]

    if len(candidates) != 1:
        return None

    child_column = candidates[0]["from"]
    parent_column = candidates[0]["to"]

    if not parent_column:
        primary_keys = [
            row["name"]
            for row in get_schema(
                connection, "tea_houses"
            )
            if row["pk"]
        ]

        if len(primary_keys) != 1:
            return None

        parent_column = primary_keys[0]

    return child_column, parent_column


def profile_sources(connection, tables):
    print_section("6. SOURCE DISTRIBUTION AND COVERAGE")

    for table in (
        "place_sources",
        "detail_evidence",
    ):
        if table not in tables:
            continue

        source = find_column(
            connection,
            table,
            (
                "provider",
                "source_provider",
                "source_type",
                "source",
                "map_service",
            ),
        )

        if source:
            print_distribution(
                connection, table, source
            )
        else:
            print(f"{table}: source column not detected.")


    # Collection history by actual data provider.
    if {
        "collection_logs", "place_sources"
    }.issubset(tables):

        rows = connection.execute(
            """
            SELECT
                s.provider,
                COUNT(*) AS count
            FROM collection_logs AS l
            JOIN place_sources AS s
                ON l.source_record_id = s.source_record_id
            GROUP BY s.provider
            ORDER BY count DESC
            """
        ).fetchall()

        print("\nCollection logs by provider:")

        for row in rows:
            print(
                f"  {row['provider']:<30}"
                f"{row['count']:>6}"
            )

        if "collection_method" in get_columns(
            connection, "collection_logs"
        ):
            print_distribution(
                connection,
                "collection_logs",
                "collection_method",
            )

    if not {
        "tea_houses", "place_sources"
    }.issubset(tables):
        return

    relationship = find_parent_relationship(
        connection, "place_sources"
    )

    if not relationship:
        print(
            "\nSource coverage skipped: "
            "parent foreign key not detected."
        )
        return

    child_key, parent_key = map(
        quote_identifier, relationship
    )

    source = find_column(
        connection,
        "place_sources",
        (
            "source",
            "source_name",
            "source_type",
            "source_provider",
            "provider",
            "map_service",
        ),
    )

    measures = {
        "Source records per store":
            f"COUNT(s.{child_key})"
    }

    if source:
        source_col = quote_identifier(source)

        placeholders = ", ".join(
            "?" for _ in UNKNOWN_VALUES
        )

        measures["Distinct known sources per store"] = (
            "COUNT(DISTINCT CASE "
            f"WHEN TRIM(CAST(s.{source_col} AS TEXT)) <> '' "
            f"AND LOWER(TRIM(CAST(s.{source_col} AS TEXT))) "
            f"NOT IN ({placeholders}) "
            f"THEN LOWER(TRIM(CAST(s.{source_col} AS TEXT))) "
            "END)"
        )

    for label, expression in measures.items():
        params = (
            UNKNOWN_VALUES
            if "Distinct" in label
            else ()
        )

        rows = connection.execute(
            f"""
            WITH coverage AS (
                SELECT
                    t.{parent_key},
                    {expression} AS source_count
                FROM tea_houses AS t
                LEFT JOIN place_sources AS s
                    ON t.{parent_key} = s.{child_key}
                GROUP BY t.{parent_key}
            )
            SELECT source_count, COUNT(*) AS stores
            FROM coverage
            GROUP BY source_count
            ORDER BY source_count
            """,
            params,
        ).fetchall()

        print(f"\n{label}:")

        for row in rows:
            print(
                f"  {row['source_count']} source(s): "
                f"{row['stores']} store(s)"
            )


def profile_details(connection, tables):
    print_section("7. DETAIL COVERAGE")

    if not {
        "tea_houses", "tea_house_details"
    }.issubset(tables):
        print("Required tables not found.")
        return

    total = count_records(connection, "tea_houses")
    table = "tea_house_details"

    relationship = find_parent_relationship(
        connection, table
    )

    if not relationship:
        print(
            "Store-level coverage skipped: "
            "parent foreign key not detected."
        )
    else:
        child_key, parent_key = map(
            quote_identifier, relationship
        )

        covered = connection.execute(
            f"""
            SELECT COUNT(DISTINCT t.{parent_key})
            FROM tea_houses AS t
            JOIN tea_house_details AS d
                ON t.{parent_key} = d.{child_key}
            """
        ).fetchone()[0]

        print(
            f"Stores with detail rows: {covered}/{total} "
            f"({format_percentage(percentage(covered, total))})"
        )

        print(f"Stores without detail rows: {total - covered}")

    columns = get_columns(connection, table)

    print("\nField-level detail coverage:")
    print(
        f"{'Field':<30}"
        f"{'Present rows':>14}"
        f"{'Detail rows %':>16}"
        f"{'All stores %':>16}"
    )

    for field in DETAIL_FIELDS:
        if field not in columns:
            if field == "currency":
                print(
                    f"{field:<30} Not applicable "
                    "(KRW-only recommendation schema)"
                )
            else:
                print(f"{field:<30} Column not found")
            continue

        stats = profile_column(
            connection, table, field
        )

        store_rate = None

        if relationship:
            col = quote_identifier(field)

            placeholders = ", ".join(
                "?" for _ in UNKNOWN_VALUES
            )

            present_stores = connection.execute(
                f"""
                SELECT COUNT(DISTINCT t.{parent_key})
                FROM tea_houses AS t
                JOIN tea_house_details AS d
                    ON t.{parent_key} = d.{child_key}
                WHERE d.{col} IS NOT NULL
                  AND TRIM(CAST(d.{col} AS TEXT)) <> ''
                  AND LOWER(TRIM(CAST(d.{col} AS TEXT)))
                      NOT IN ({placeholders})
                """,
                UNKNOWN_VALUES,
            ).fetchone()[0]

            store_rate = percentage(
                present_stores, total
            )

        print(
            f"{field:<30}"
            f"{stats['present']:>14}"
            f"{format_percentage(stats['completeness']):>16}"
            f"{format_percentage(store_rate):>16}"
        )


def profile_duplicates(connection, tables):
    print_section("8. POTENTIAL DUPLICATES")

    if "tea_houses" not in tables:
        return

    table = "tea_houses"

    name = find_column(
        connection,
        table,
        (
            "store_name_ko",
            "name_ko",
            "store_name",
            "place_name",
            "name",
        ),
    )

    address = find_column(
        connection,
        table,
        (
            "road_addr",
            "road_address",
            "address",
            "jibun_addr",
            "jibun_address",
        ),
    )

    checks = [
        ("Repeated store names", [name]),
        ("Repeated addresses", [address]),
        ("Repeated name and address", [name, address]),
    ]

    for label, fields in checks:
        if not all(fields):
            print(f"\n{label}: skipped")
            continue

        expressions = [
            f"LOWER(TRIM(CAST({quote_identifier(field)} AS TEXT)))"
            for field in fields
        ]

        group_by = ", ".join(expressions)

        placeholders = ", ".join(
            "?" for _ in UNKNOWN_VALUES
        )

        conditions = " AND ".join(
            f"{expression} <> '' "
            f"AND {expression} NOT IN ({placeholders})"
            for expression in expressions
        )

        rows = connection.execute(
            f"""
            SELECT {group_by}, COUNT(*) AS count
            FROM {quote_identifier(table)}
            WHERE {conditions}
            GROUP BY {group_by}
            HAVING COUNT(*) > 1
            ORDER BY count DESC
            """,
            UNKNOWN_VALUES * len(fields),
        ).fetchall()

        print(f"\n{label}: {len(rows)} group(s)")

        for row in rows[:30]:
            print(f"  {tuple(row)}")

        if len(rows) > 30:
            print("  Additional groups omitted.")

    print(
        "\nNote: These are duplicate candidates, "
        "not confirmed duplicate entities."
    )


def profile_freshness(connection, tables):
    print_section("9. DATA FRESHNESS")

    now = datetime.now(timezone.utc)

    timestamp_fields = (
        "collected_at",
        "first_collected_at",
        "last_collected_at",
        "checked_at",
        "updated_at",
        "created_at",
        "verified_at",
        "reviewed_at",
        "last_verified_at",
        "observed_at",
        "source_updated_at",
        "fetched_at",
    )

    for table in tables:
        columns = get_columns(connection, table)

        for field in timestamp_fields:
            if field not in columns:
                continue

            rows = connection.execute(
                f"""
                SELECT {quote_identifier(field)}
                FROM {quote_identifier(table)}
                """
            ).fetchall()

            valid_dates = []
            missing = 0
            invalid = 0
            future = 0
            naive = 0

            buckets = {
                "0-30 days": 0,
                "31-90 days": 0,
                "91-180 days": 0,
                "181+ days": 0,
            }

            for row in rows:
                value = row[0]

                if (
                    value is None
                    or not str(value).strip()
                    or str(value).strip().lower()
                    in UNKNOWN_VALUES
                ):
                    missing += 1
                    continue

                try:
                    parsed = datetime.fromisoformat(
                        str(value).strip().replace(
                            "Z", "+00:00"
                        )
                    )

                    if parsed.tzinfo is None:
                        naive += 1
                        parsed = parsed.replace(
                            tzinfo=timezone.utc
                        )

                    parsed = parsed.astimezone(
                        timezone.utc
                    )

                except (ValueError, TypeError, OverflowError):
                    invalid += 1
                    continue

                valid_dates.append(parsed)

                if parsed > now:
                    future += 1
                    continue

                age = (now - parsed).days

                if age <= 30:
                    buckets["0-30 days"] += 1
                elif age <= 90:
                    buckets["31-90 days"] += 1
                elif age <= 180:
                    buckets["91-180 days"] += 1
                else:
                    buckets["181+ days"] += 1

            print(f"\n{table}.{field}")
            print(f"  Total records: {len(rows)}")
            print(f"  Missing timestamps: {missing}")
            print(f"  Invalid timestamps: {invalid}")
            print(f"  Future timestamps: {future}")
            print(f"  Timezone unspecified: {naive}")

            if valid_dates:
                print(f"  Oldest: {min(valid_dates).isoformat()}")
                print(f"  Latest: {max(valid_dates).isoformat()}")

            for label, count in buckets.items():
                print(f"  {label}: {count}")

    print(
        "\nNote: Collection or update timestamps "
        "do not establish real-world freshness."
    )


def print_summary(connection, tables):
    print_section("10. BASELINE SUMMARY")

    for table in tables:
        print(
            f"{table:<30}"
            f"{count_records(connection, table):>8}"
        )

    print("\nDatabase profiling completed.")
    print("No INSERT, UPDATE, DELETE or schema changes executed.")
    print("No external API calls executed.")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(
        description="Read-only Tea-Express data profiling"
    )

    parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB_PATH,
        help="Path to the SQLite database",
    )

    args = parser.parse_args()

    print_section("TEA-EXPRESS DATA QUALITY BASELINE")
    print(f"Database: {args.db.resolve()}")
    print(f"Profiling time: {datetime.now(timezone.utc).isoformat()}")
    print("Connection mode: READ ONLY")

    connection = connect_read_only(args.db)

    try:
        # Keep all profiling queries in one read transaction.
        connection.execute("BEGIN")

        tables = get_tables(connection)

        check_integrity(connection)
        profile_schema(connection, tables)
        profile_missing_values(connection, tables)
        profile_categories(connection, tables)
        profile_regions(connection, tables)
        profile_sources(connection, tables)
        profile_details(connection, tables)
        profile_duplicates(connection, tables)
        profile_freshness(connection, tables)
        print_summary(connection, tables)

    finally:
        connection.close()


if __name__ == "__main__":
    main()
