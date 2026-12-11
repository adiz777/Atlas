"""Export the ATLAS core engine's OpenAPI schema for the shared client contracts.

The desktop and Android clients both bind to the core engine's HTTP API. To
stop the clients from drifting away from the server, this script exports the
server's own OpenAPI document into ``packages/api-contracts/openapi.json``. The
TypeScript types in ``src/schema.d.ts`` are then generated from that file with
``openapi-typescript``, and Kotlin clients can generate from the same JSON.

Run it from the repository root:

    python packages/api-contracts/scripts/export_openapi.py

The script is deterministic: it writes sorted keys and a trailing newline so
the committed file only changes when the API actually changes.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

# scripts/ -> api-contracts/ -> packages/ -> repository root
REPO_ROOT = Path(__file__).resolve().parents[3]
OUTPUT_PATH = REPO_ROOT / "packages" / "api-contracts" / "openapi.json"


def _prepare_environment() -> None:
    """Point the core engine at a throwaway database before importing it.

    Importing :mod:`atlas.core.app` builds the SQLModel metadata and opens the
    configured database. The export must never touch the developer's working
    database, so a temporary file is used instead.
    """
    os.environ.setdefault("ATLAS_ENV", "test")
    os.environ["ATLAS_DATABASE_URL"] = (
        f"sqlite:///{Path(tempfile.gettempdir()) / 'atlas-openapi-export.db'}"
    )


def export_schema() -> dict[str, object]:
    """Build the core engine app and return its OpenAPI document."""
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))

    _prepare_environment()

    # Importing the app module also creates the app instance (and therefore the
    # throwaway database), which is what we want for the schema export.
    from atlas.core.app import app

    return app.openapi()


def write_schema(schema: dict[str, object], destination: Path) -> None:
    """Write the schema to ``destination`` in a deterministic format."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(schema, indent=2, sort_keys=True, ensure_ascii=False)
    destination.write_text(f"{payload}\n", encoding="utf-8")


def main() -> int:
    """Export the schema and report where it was written."""
    schema = export_schema()
    write_schema(schema, OUTPUT_PATH)
    path_count = len(schema.get("paths", {}))
    schema_count = len(schema.get("components", {}).get("schemas", {}))
    print(f"Wrote {OUTPUT_PATH.relative_to(REPO_ROOT)}")
    print(f"  paths:   {path_count}")
    print(f"  schemas: {schema_count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
