"""Provision a local API key for the ATLAS desktop client.

The desktop client authenticates to the local core engine with an API key
that lives in the operating system's credential store (or in the
``ATLAS_DESKTOP_API_KEY`` environment variable during development). This
script mints such a key against a local ATLAS database and prints it **once**
— the core engine only stores a hash, so the plaintext cannot be recovered
afterwards.

The script is a developer tool: it operates on the database named by
``ATLAS_DATABASE_URL`` (or the path given with ``--database``) and creates one
administrator account and one API key. It never contacts a remote service.

Usage:

    python desktop/scripts/provision_local_key.py --database .atlas-dev.db

The key is printed on the last line, so it can be captured directly:

    $env:ATLAS_DESKTOP_API_KEY = python desktop/scripts/provision_local_key.py \\
        --database .atlas-dev.db
"""

from __future__ import annotations

import argparse
import os
import pathlib
import secrets
import sys

# The script lives in `desktop/scripts/`, so the repository root — the
# directory that holds the `atlas` package — is not on `sys.path` when the
# script is run directly. Add it before the core engine is imported.
_REPOSITORY_ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(_REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPOSITORY_ROOT))


def parse_args() -> argparse.Namespace:
    """Parse the command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Mint an ATLAS API key for the local desktop client.",
    )
    parser.add_argument(
        "--database",
        type=pathlib.Path,
        default=None,
        help=(
            "Path to the SQLite database to provision. Defaults to the "
            "ATLAS_DATABASE_URL environment variable."
        ),
    )
    parser.add_argument(
        "--username",
        default="atlas-desktop",
        help="The account the key acts on behalf of.",
    )
    parser.add_argument(
        "--key-name",
        default="desktop client",
        help="The label shown for the key in the account's key list.",
    )
    parser.add_argument(
        "--print-only",
        action="store_true",
        help="Print the key on its own line and nothing else.",
    )
    return parser.parse_args()


def database_url_for(database: pathlib.Path | None) -> str:
    """Return the database URL the core engine should use."""
    if database is not None:
        resolved = database.resolve()
        resolved.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{resolved.as_posix()}"
    existing = os.environ.get("ATLAS_DATABASE_URL")
    if existing:
        return existing
    default = pathlib.Path.cwd() / ".atlas-dev.db"
    return f"sqlite:///{default.resolve().as_posix()}"


def main() -> int:
    """Provision the account and the API key, then print the plaintext key."""
    args = parse_args()
    database_url = database_url_for(args.database)
    os.environ["ATLAS_DATABASE_URL"] = database_url
    # The desktop client talks to a local engine; the key is short-lived and
    # scoped to the local development database.
    os.environ.setdefault("ATLAS_ENV", "development")
    os.environ.setdefault(
        "ATLAS_SECRET_KEY",
        secrets.token_urlsafe(48),
    )

    # The imports happen after the environment is prepared because the core
    # engine reads its settings at import time.
    from sqlmodel import Session, select

    from atlas.core.config import get_settings
    from atlas.core.db.base import create_db_and_tables, engine
    from atlas.core.db.models import ApiKey, User

    settings = get_settings()
    create_db_and_tables()

    with Session(engine) as session:
        user = session.exec(select(User).where(User.username == args.username)).first()
        if user is None:
            user = User(
                username=args.username,
                email=f"{args.username}@localhost",
                is_superuser=True,
                is_verified=True,
            )
            user.compute_password_hash(secrets.token_urlsafe(32))
            session.add(user)
            session.commit()
            session.refresh(user)

        plaintext = ApiKey.generate_plaintext_key(settings.api_key_prefix_length)
        record = ApiKey(
            name=args.key_name,
            prefix=ApiKey.extract_prefix(plaintext, settings.api_key_prefix_length),
            key_hash=ApiKey.hash_key(plaintext),
            user_id=user.id,
        )
        session.add(record)
        session.commit()

    if args.print_only:
        print(plaintext)
    else:
        print(f"database: {database_url}")
        print(f"account:  {args.username}")
        print(f"key name: {args.key_name}")
        print("")
        print("API key (shown once, store it in the OS credential store):")
        print(plaintext)
    return 0


if __name__ == "__main__":
    sys.exit(main())
