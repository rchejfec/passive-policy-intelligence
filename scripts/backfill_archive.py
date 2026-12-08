"""Backfill articles from archive/rss_archive.csv into the articles table.

Sets created_at to the date_fetched from the archive so the delivery engine's
lookback filter naturally excludes these articles. Safe to re-run — duplicate
links are silently ignored via ON CONFLICT.
"""

import csv
import sys
from pathlib import Path

import psycopg2

sys.path.insert(0, str(Path(__file__).parent.parent))
from src.management.db_utils import get_db_connection

ARCHIVE_CSV = Path(__file__).parent.parent / "archive" / "rss_archive.csv"


def load_source_map(conn) -> dict:
    with conn.cursor() as cur:
        cur.execute("SELECT name, id FROM sources")
        return {name: sid for name, sid in cur.fetchall()}


def main():
    print("--- Backfill from RSS Archive ---")

    conn = None
    try:
        conn = get_db_connection()
        source_map = load_source_map(conn)

        with open(ARCHIVE_CSV, newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))

        inserted = 0
        skipped_conflict = 0
        skipped_no_source = []

        with conn.cursor() as cur:
            for row in rows:
                source_id = source_map.get(row["source_name"])
                if source_id is None:
                    skipped_no_source.append(row["source_name"])
                    continue

                cur.execute("""
                    INSERT INTO articles
                        (source_id, title, link, published_date, retrieved_from_url, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT (link) DO NOTHING
                """, (
                    source_id,
                    row["title"],
                    row["link"],
                    row["published_date"] or None,
                    row["feed_url"],
                    row["date_fetched"],
                ))

                if cur.rowcount == 1:
                    inserted += 1
                else:
                    skipped_conflict += 1

        conn.commit()

        print(f"  Inserted:          {inserted}")
        print(f"  Already existed:   {skipped_conflict}")

        unknown = set(skipped_no_source)
        if unknown:
            print(f"  Unknown sources ({len(unknown)}):")
            for name in sorted(unknown):
                print(f"    - {name}")
        else:
            print("  Unknown sources:   0")

        print("Done.")

    except Exception as e:
        if conn:
            conn.rollback()
        print(f"Error: {e}")
        raise
    finally:
        if conn:
            conn.close()


if __name__ == "__main__":
    main()