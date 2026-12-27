"""Reuse seven prior semantic review decisions; never copy raw web or map content."""
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

DB_DIR = Path("data_pipeline/database")
SOURCE = DB_DIR / "tea_express_screened_candidates.db"
VERIFIED = DB_DIR / "tea_express_verified.db"
OUTPUT = DB_DIR / "tea_express_enriched.db"

def open_readonly(path):
    if not path.is_file():
        raise FileNotFoundError(path)
    conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn

def reuse_reviews(source=SOURCE, verified=VERIFIED, output=OUTPUT):
    if output.exists():
        raise FileExistsError(f"Destination already exists: {output}")
    with closing(open_readonly(verified)) as prior:
        reviews = prior.execute("""
            SELECT s.source_place_id, s.source_name, s.source_address,
                   t.category AS original_category,
                   e.observed_value, e.source_type, e.source_url,
                   e.reference_note, e.checked_at
            FROM place_sources AS s
            JOIN tea_houses AS t ON t.tea_house_id = s.tea_house_id
            JOIN detail_evidence AS e ON e.tea_house_id = s.tea_house_id
            WHERE s.provider = 'sbiz_public_data'
              AND e.field_name = 'category'
        """).fetchall()
    if len(reviews) != 7 or len({r["source_place_id"] for r in reviews}) != 7:
        raise ValueError("Expected seven distinct reviewed SBIZ source IDs.")

    with TemporaryDirectory(dir=output.parent) as tmp:
        staged = Path(tmp) / "staged.db"
        with closing(open_readonly(source)) as src, closing(sqlite3.connect(staged)) as conn:
            src.backup(conn)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON")
            with conn:
                if conn.execute("SELECT COUNT(*) FROM tea_houses").fetchone()[0] != 211:
                    raise ValueError("Expected the reviewed 211-candidate snapshot.")
                if conn.execute("SELECT COUNT(*) FROM detail_evidence").fetchone()[0] != 124:
                    raise ValueError("Expected 124 existing administrative evidence records.")
                if conn.execute("PRAGMA foreign_key_check").fetchall():
                    raise ValueError("Input DB contains foreign key violations.")
                seen = set()
                for r in reviews:
                    now = conn.execute("""
                        SELECT s.tea_house_id, s.source_name, s.source_address, t.category
                        FROM place_sources AS s
                        JOIN tea_houses AS t ON t.tea_house_id = s.tea_house_id
                        WHERE s.provider = 'sbiz_public_data' AND s.source_place_id = ?
                    """, (r["source_place_id"],)).fetchone()
                    if (now is None or now["source_name"] != r["source_name"]
                            or now["source_address"] != r["source_address"]
                            or now["tea_house_id"] in seen or now["category"] != "unknown"):
                        raise ValueError(f"Identity/category mismatch: {r['source_place_id']}")
                    category = r["observed_value"]
                    if category != r["original_category"] or category not in (
                        "traditional_tea_house", "tea_house", "specialty_tea_shop", "tea_experience_venue"
                    ):
                        raise ValueError("Prior category decision is inconsistent.")
                    if r["source_type"] not in ("official_website", "official_social_media", "third_party_website"):
                        raise ValueError("Unexpected prior evidence source.")
                    if not r["source_url"]:
                        raise ValueError("Prior evidence URL is missing.")
                    tid = now["tea_house_id"]
                    seen.add(tid)
                    conn.execute("""
                        UPDATE tea_houses SET category = ?,
                        updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
                        WHERE tea_house_id = ?
                    """, (category, tid))
                    # An own semantic classification, not a quotation or raw web record.
                    # Retain original evidence time and source URL; no new observation claimed.
                    conn.execute("""
                        INSERT INTO detail_evidence (
                            tea_house_id, field_name, observed_value, source_type,
                            source_url, reference_note, checked_at
                        ) VALUES (?, 'category', ?, ?, ?, ?, ?)
                    """, (tid, category, r["source_type"], r["source_url"],
                          (r["reference_note"] or "") + " | Reused prior semantic review using exact SBIZ ID, name and address; not rechecked.",
                          r["checked_at"]))
                    print(f"Copied category: {r['source_name']} | {category} | ID {tid}")

                n = conn.execute("SELECT COUNT(*) FROM tea_houses WHERE category != 'unknown'").fetchone()[0]
                e = conn.execute("SELECT COUNT(*) FROM detail_evidence").fetchone()[0]
                if n != 7 or e != 131:
                    raise ValueError("Unexpected classification/evidence counts.")
                if [r[0] for r in conn.execute("PRAGMA integrity_check")] != ["ok"]:
                    raise ValueError("Integrity check failed.")
                if conn.execute("PRAGMA foreign_key_check").fetchall():
                    raise ValueError("Foreign key violations.")
        if output.exists():
            raise FileExistsError(output)
        staged.rename(output)

    print("Previously reviewed categories copied: 7")
    print("Unclassified candidates: 204")
    print("Detail evidence: 131")
    print("Integrity: ok")
    print("FK violations: []")
    print("New web/API calls: 0")
    print("New raw web content stored: 0")
    print(f"Database: {output}")

if __name__ == "__main__":
    reuse_reviews()
