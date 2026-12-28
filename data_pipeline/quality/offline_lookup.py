import json
import sqlite3

from pathlib import Path
from contextlib import closing

DB = (
    Path(__file__).resolve().parents[1]
    / "database"
    / "tea_express_offline_ready.db"
)


def get_store_evidence(
    tea_house_id: int,
    field_name: str | None = None,
) -> dict:

    with closing(sqlite3.connect(
        DB.as_uri() + "?mode=ro",
        uri=True
    )) as conn:

        conn.row_factory = sqlite3.Row

        store = conn.execute("""
            SELECT *
            FROM tea_houses
            WHERE tea_house_id = ?
        """, (tea_house_id,)).fetchone()

        if store is None:
            return {"status": "store_not_found"}

        query = """
            SELECT *
            FROM offline_field_observations
            WHERE tea_house_id = ?
              AND evidence_status != 'already_in_evidence'
        """

        params = [tea_house_id]

        if field_name is not None:
            query += " AND field_name = ?"
            params.append(field_name)

        query += " ORDER BY field_name, evidence_status"

        observations = [
            dict(row)
            for row in conn.execute(query, params)
        ]

        details = conn.execute("""
            SELECT *
            FROM tea_house_details
            WHERE tea_house_id = ?
        """, (tea_house_id,)).fetchone()

        evidence_metadata = [
            dict(row)
            for row in conn.execute("""
                SELECT
                    e.field_name,
                    e.observed_value,
                    e.source_url,
                    e.reference_note,
                    p.source_place_id
                FROM detail_evidence e
                LEFT JOIN place_sources p
                    ON p.source_record_id = e.source_record_id
                WHERE e.tea_house_id = ?
                  AND (? IS NULL OR e.field_name = ?)
            """, (tea_house_id, field_name, field_name))
        ]

        return {
            "status": "success" if observations else "no_evidence",
            "store": dict(store),
            "details": dict(details) if details else None,
            "requested_field": field_name,
            "observations": observations,
            "evidence_metadata": evidence_metadata,
            "observation_count": len(observations),
        }


if __name__ == "__main__":

    import argparse

    parser = argparse.ArgumentParser()

    parser.add_argument("tea_house_id", type=int)
    parser.add_argument("field_name", nargs="?")

    args = parser.parse_args()

    result = get_store_evidence(
        args.tea_house_id,
        args.field_name
    )

    print(json.dumps(
        result,
        ensure_ascii=False,
        indent=2
    ))