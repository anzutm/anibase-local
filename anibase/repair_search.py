"""Rebuild the local search index while AniBase is stopped."""

import argparse
import os
import sqlite3

from anibase import constants
from anibase.db import SCHEMA_VERSION, db_connection, rebuild_anime_fts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    if not os.path.isfile(constants.DB_PATH):
        parser.exit(1, "No library database found. Start AniBase to initialize it first.\n")
    try:
        with db_connection(timeout=0.5) as conn:
            if conn.execute("PRAGMA user_version").fetchone()[0] != SCHEMA_VERSION:
                parser.exit(1, "Start this version of AniBase to update the database before repairing search.\n")
        count = rebuild_anime_fts()
        with db_connection(timeout=0.5) as conn:
            disabled = conn.execute("SELECT 1 FROM schema_features WHERE name = 'fts5_unavailable'").fetchone()
        if disabled:
            parser.exit(1, "FTS5 is unavailable in this SQLite installation.\n")
    except (sqlite3.Error, OSError) as error:
        parser.exit(1, f"Search repair failed: {error}\n")
    print(f"Search index rebuilt for {count} titles.")


if __name__ == "__main__":
    main()
