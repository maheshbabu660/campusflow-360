"""Build a separately migrated database copy; never migrate a source in place."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from migrations import migrate_database_copy


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Copy a CampusFlow SQLite database and apply additive academic migrations to the copy."
    )
    parser.add_argument("--source", required=True, type=Path, help="Existing database or verified backup (read-only).")
    parser.add_argument("--target", required=True, type=Path, help="New migrated database path; it must not exist.")
    arguments = parser.parse_args()
    result = migrate_database_copy(arguments.source, arguments.target)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
