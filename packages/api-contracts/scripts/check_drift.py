"""Fail when the committed OpenAPI schema no longer matches the core engine.

CI runs this so that a server-side API change cannot land without the shared
client contracts being regenerated.

Run it from the repository root:

    python packages/api-contracts/scripts/check_drift.py
"""

from __future__ import annotations

import sys
from pathlib import Path

from export_openapi import OUTPUT_PATH, REPO_ROOT, export_schema, write_schema

TEMP_PATH = Path(REPO_ROOT) / "packages" / "api-contracts" / "openapi.drift.json"


def main() -> int:
    """Compare the freshly generated schema with the committed one."""
    if not OUTPUT_PATH.exists():
        print(
            f"error: {OUTPUT_PATH.relative_to(REPO_ROOT)} is missing. "
            "Run 'npm run contracts:export' to create it.",
            file=sys.stderr,
        )
        return 1

    write_schema(export_schema(), TEMP_PATH)
    try:
        committed = OUTPUT_PATH.read_text(encoding="utf-8")
        generated = TEMP_PATH.read_text(encoding="utf-8")
    finally:
        TEMP_PATH.unlink(missing_ok=True)

    if committed == generated:
        print("OpenAPI schema is up to date.")
        return 0

    print(
        "error: the committed OpenAPI schema is stale. "
        "Run 'npm run contracts:generate' and commit the result.",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
